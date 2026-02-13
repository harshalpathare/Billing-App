from flask import Flask, render_template, request, jsonify, send_file
from flask_sqlalchemy import SQLAlchemy
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from num2words import num2words
import io

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# --- Database Model ---
class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    hsn_code = db.Column(db.String(20))
    price = db.Column(db.Float)
    gst_rate = db.Column(db.Float)

# --- Shop Settings ---
SHOP_DETAILS = {
    "name": "RATANLAL MANIKLAL BOHARA",
    "address": "PAVNA NAGAR, PUNE - 410406, MAHARASHTRA",
    "gstin": "27AHEPB3724H1ZP",
}

@app.route('/')
def index():
    return render_template('index.html')

# --- INVENTORY API ---

@app.route('/api/products', methods=['GET'])
def get_products():
    products = Product.query.all()
    return jsonify([{"id": p.id, "name": p.name, "hsn": p.hsn_code, "price": p.price, "gst": p.gst_rate} for p in products])

@app.route('/api/save_product', methods=['POST'])
def save_product():
    data = request.json
    name = data.get('name', '').strip()
    hsn = data.get('hsn', '---')
    
    try:
        price = float(data.get('price') or 0)
        gst = float(data.get('gst') or data.get('gstRate') or 0)
    except (ValueError, TypeError):
        price, gst = 0.0, 0.0

    if not name:
        return jsonify({"error": "Product name is required"}), 400

    product = Product.query.filter_by(name=name).first()
    if product:
        product.hsn_code = hsn
        product.price = price
        product.gst_rate = gst
    else:
        new_product = Product(name=name, hsn_code=hsn, price=price, gst_rate=gst)
        db.session.add(new_product)
    
    db.session.commit()
    return jsonify({"message": "Success", "gst_saved": gst})

@app.route('/api/edit_product/<int:id>', methods=['PUT'])
def edit_product(id):
    product = Product.query.get(id)
    if not product:
        return jsonify({"error": "Product not found"}), 404
    
    data = request.json
    product.name = data.get('name', product.name).strip()
    product.hsn_code = data.get('hsn', product.hsn_code)
    product.price = float(data.get('price', product.price))
    product.gst_rate = float(data.get('gst', product.gst_rate))
    
    db.session.commit()
    return jsonify({"message": "Updated successfully"})

@app.route('/api/delete_product/<int:id>', methods=['DELETE'])
def delete_product_api(id):
    product = Product.query.get(id)
    if product:
        try:
            db.session.delete(product)
            db.session.commit()
            return jsonify({"message": "Deleted"}), 200
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 500
    return jsonify({"error": "Not found"}), 404

# --- PDF GENERATION ---

@app.route('/api/generate_pdf', methods=['POST'])
def generate_pdf():
    data = request.json
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    cols = {
        "left": 30, "sr": 55, "desc": 235, "hsn": 290, 
        "qty": 345, "rate": 405, "gst": 480, "right": 565
    }

    # Header & Outer Border
    c.rect(30, 30, width - 60, height - 60)
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(width/2, height - 55, "TAX INVOICE")
    c.setFont("Helvetica-Bold", 18)
    c.drawCentredString(width/2, height - 80, SHOP_DETAILS["name"])
    c.setFont("Helvetica", 9)
    c.drawCentredString(width/2, height - 95, f"{SHOP_DETAILS['address']} | GSTIN: {SHOP_DETAILS['gstin']}")
    c.line(30, height - 105, width - 30, height - 105)

    # Customer Info
    c.setFont("Helvetica-Bold", 10)
    c.drawString(40, height - 120, f"BILL TO: {data.get('customer_name', 'Cash').upper()}")
    c.setFont("Helvetica", 10)
    c.drawString(40, height - 135, f"GSTIN: {data.get('customer_gst', '---')}")
    c.drawRightString(width - 40, height - 120, f"Inv No: {data.get('bill_no', '---')}")
    c.drawRightString(width - 40, height - 135, f"Date: {data.get('bill_date', '---')}")
    c.line(30, height - 145, width - 30, height - 145)

    # Table Header
    y_header = height - 165
    c.setFont("Helvetica-Bold", 9)
    c.drawString(cols["left"] + 5, y_header, "Sr.")
    c.drawString(cols["sr"] + 5, y_header, "Item Description")
    c.drawString(cols["desc"] + 5, y_header, "HSN")
    c.drawString(cols["hsn"] + 5, y_header, "Qty")
    c.drawString(cols["qty"] + 5, y_header, "Rate")
    c.drawString(cols["rate"] + 5, y_header, "GST %")
    c.drawRightString(cols["right"] - 5, y_header, "Amount")
    c.line(30, y_header - 8, width - 30, y_header - 8)

    # Items Loop
    y_item = y_header - 25
    subtotal_taxable = 0
    total_gst_amt = 0
    
    for idx, item in enumerate(data.get('items', [])):
        qty_str = str(item['qty'])
        qty_num = float(''.join(filter(lambda x: x.isdigit() or x == '.', qty_str)) or 1)
        rate = float(item['price'])
        gst_p = float(item['gstRate'])
        
        line_taxable = qty_num * rate
        line_total = float(item['total'])
        line_gst_amt = line_total - line_taxable
        
        total_gst_amt += line_gst_amt
        subtotal_taxable += line_taxable

        c.setFont("Helvetica", 9)
        c.drawString(cols["left"] + 5, y_item, str(idx + 1))
        c.setFont("Helvetica-Bold", 9) 
        c.drawString(cols["sr"] + 5, y_item, str(item['name']).upper()[:35])
        c.setFont("Helvetica", 9)
        c.drawString(cols["desc"] + 5, y_item, str(item.get('hsn', '---')))
        c.drawString(cols["hsn"] + 5, y_item, qty_str)
        c.drawString(cols["qty"] + 5, y_item, f"{rate:.2f}")
        c.drawString(cols["rate"] + 5, y_item, f"{gst_p}%")
        c.drawRightString(cols["right"] - 5, y_item, f"{line_total:.2f}")
        
        c.setStrokeColorRGB(0.9, 0.9, 0.9)
        c.line(30, y_item - 8, width - 30, y_item - 8)
        c.setStrokeColorRGB(0, 0, 0)
        y_item -= 25

    # Grid Locking
    final_y = y_item + 17 
    c.line(30, final_y, width - 30, final_y)
    for x in cols.values():
        c.line(x, height - 145, x, final_y)

    # Fixed Footer
    footer_y = 220 
    trans_charge = float(data.get('transport_cost') or 0)
    other_charge = float(data.get('other_cost') or 0)
    grand_total = float(data.get('total') or 0)

    # Tax Summary Box
    c.rect(30, footer_y - 55, 205, 55)
    c.setFont("Helvetica-Bold", 8)
    c.drawString(35, footer_y - 12, "TAX SUMMARY")
    c.setFont("Helvetica", 8)
    c.drawString(35, footer_y - 28, f"CGST: Rs. {(total_gst_amt/2):.2f}")
    c.drawString(35, footer_y - 43, f"SGST: Rs. {(total_gst_amt/2):.2f}")

    # Totals
    c.setFont("Helvetica", 10)
    c.drawRightString(width - 160, footer_y - 10, "Sub-Total (Items):")
    c.drawRightString(width - 40, footer_y - 10, f"{(subtotal_taxable + total_gst_amt):.2f}")
    c.drawRightString(width - 160, footer_y - 25, "Transport (+):")
    c.drawRightString(width - 40, footer_y - 25, f"{trans_charge:.2f}")
    c.drawRightString(width - 160, footer_y - 40, "Other (+):")
    c.drawRightString(width - 40, footer_y - 40, f"{other_charge:.2f}")

    # Grand Total
    c.setFillColor(colors.whitesmoke)
    c.rect(width - 250, footer_y - 75, 220, 25, fill=1)
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(width - 240, footer_y - 68, "GRAND TOTAL:")
    c.drawRightString(width - 40, footer_y - 68, f"Rs. {grand_total:.2f}")

    # Amount in Words
    try:
        amt_words = num2words(int(grand_total), lang='en_IN').capitalize()
        c.setFont("Helvetica-Oblique", 9)
        c.drawString(30, footer_y - 95, f"Amount in Words: {amt_words} Rupees Only")
    except:
        pass

    # Signature
    c.setFont("Helvetica-Bold", 9)
    c.drawRightString(width - 40, 85, f"For {SHOP_DETAILS['name']}")
    c.setDash(1, 2)
    c.line(width - 180, 55, width - 40, 55)
    c.setDash()
    c.drawRightString(width - 40, 40, "Authorised Signatory")

    c.save()
    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name=f"Invoice_{data.get('bill_no')}.pdf", mimetype='application/pdf')

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0', port=5000, debug=True)