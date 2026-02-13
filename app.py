import hashlib
import io
import os
from flask import Flask, render_template, request, jsonify, send_file
from flask_sqlalchemy import SQLAlchemy
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from num2words import num2words
from reportlab.pdfbase import pdfdoc

# --- 1. CRITICAL PDF FIX FOR WINDOWS ---
def force_md5(data=b'', **kwargs):
    return hashlib.new('md5', data)

pdfdoc.md5 = force_md5
hashlib.md5 = force_md5
# ---------------------------------------

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# --- 2. DATABASE MODEL ---
class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    hsn_code = db.Column(db.String(20))
    price = db.Column(db.Float)
    gst_rate = db.Column(db.Float)

SHOP_DETAILS = {
    "name": "RATANLAL MANIKLAL BOHARA",
    "address": "PAVNA NAGAR, PUNE - 410406, MAHARASHTRA",
    "gstin": "27AHEPB3724H1ZP",
}

@app.route('/')
def index():
    return render_template('index.html')

# --- 3. INVENTORY API ---
@app.route('/api/products', methods=['GET'])
def get_products():
    products = Product.query.all()
    return jsonify([{"id": p.id, "name": p.name, "hsn": p.hsn_code, "price": p.price, "gst": p.gst_rate} for p in products])

@app.route('/api/save_product', methods=['POST'])
def save_product():
    data = request.json
    name = data.get('name', '').strip()
    product = Product.query.filter_by(name=name).first()
    if product:
        product.hsn_code = data.get('hsn', '---')
        product.price = float(data.get('price') or 0)
        product.gst_rate = float(data.get('gst') or 0)
    else:
        new_product = Product(name=name, hsn_code=data.get('hsn', '---'), 
                              price=float(data.get('price') or 0), gst_rate=float(data.get('gst') or 0))
        db.session.add(new_product)
    db.session.commit()
    return jsonify({"message": "Success"})

@app.route('/api/delete_product/<int:id>', methods=['DELETE'])
def delete_product(id):
    product = Product.query.get(id)
    if product:
        db.session.delete(product)
        db.session.commit()
    return jsonify({"message": "Deleted"})



@app.route('/api/generate_pdf', methods=['POST'])
def generate_pdf():
    try:
        data = request.json
        buffer = io.BytesIO()
        c = canvas.Canvas(buffer, pagesize=A4)
        width, height = A4

        # Column X-Coordinates
        cols = {"left": 30, "sr": 60, "desc": 250, "hsn": 310, "qty": 370, "rate": 440, "gst": 490, "right": 565}

        # 1. Outer Border & Header
        c.setLineWidth(1)
        c.rect(30, 30, width - 60, height - 60) # Main Border
        c.setFont("Helvetica-Bold", 16)
        c.drawCentredString(width/2, height - 60, "TAX INVOICE")
        c.setFont("Helvetica-Bold", 14)
        c.drawCentredString(width/2, height - 85, SHOP_DETAILS["name"])
        c.setFont("Helvetica", 9)
        c.drawCentredString(width/2, height - 100, f"{SHOP_DETAILS['address']} | GSTIN: {SHOP_DETAILS['gstin']}")
        c.line(30, height - 110, width - 30, height - 110)

        # 2. Customer Info
        c.setFont("Helvetica-Bold", 10)
        c.drawString(40, height - 125, f"BILL TO: {data.get('customer_name', 'CASH').upper()}")
        c.setFont("Helvetica", 9)
        c.drawString(40, height - 140, f"GSTIN: {data.get('customer_gst', '---')}")
        c.drawRightString(width - 40, height - 125, f"Inv No: {data.get('bill_no', '---')}")
        c.drawRightString(width - 40, height - 140, f"Date: {data.get('bill_date', '---')}")
        c.line(30, height - 150, width - 30, height - 150)

        # 3. Table Header
        y_header = height - 165
        c.setFont("Helvetica-Bold", 9)
        c.drawString(cols["left"] + 5, y_header, "Sr.")
        c.drawString(cols["sr"] + 5, y_header, "Item Description")
        c.drawString(cols["desc"] + 5, y_header, "HSN")
        c.drawString(cols["hsn"] + 5, y_header, "Qty")
        c.drawString(cols["qty"] + 5, y_header, "Rate")
        c.drawString(cols["rate"] + 5, y_header, "GST")
        c.drawRightString(cols["right"] - 5, y_header, "Amount")
        c.line(30, y_header - 8, width - 30, y_header - 8)

        # 4. Items Logic
        item_y = y_header - 22
        total_gst_amt = 0
        subtotal_items = 0
        
        for idx, item in enumerate(data.get('items', [])):
            line_total = float(item['total'])
            gst_rate = float(item['gstRate'])
            
            # Reverse calculate tax for the summary
            line_taxable = line_total / (1 + (gst_rate / 100))
            total_gst_amt += (line_total - line_taxable)
            subtotal_items += line_total

            c.setFont("Helvetica", 9)
            c.drawString(cols["left"] + 5, item_y, str(idx + 1))
            c.drawString(cols["sr"] + 5, item_y, str(item['name']).upper()[:35])
            c.drawString(cols["desc"] + 5, item_y, str(item.get('hsn', '---')))
            c.drawString(cols["hsn"] + 5, item_y, str(item['qty']))
            c.drawString(cols["qty"] + 5, item_y, f"{float(item['price']):.2f}")
            c.drawString(cols["rate"] + 5, item_y, f"{gst_rate}%")
            c.drawRightString(cols["right"] - 5, item_y, f"{line_total:.2f}")
            
            c.setStrokeColor(colors.lightgrey)
            c.line(30, item_y - 8, width - 30, item_y - 8) # Horizontal Row Line
            c.setStrokeColor(colors.black)
            item_y -= 20

        # Draw Vertical Grid Lines down to a fixed point (250)
        grid_bottom = 250 
        for x in cols.values():
            c.line(x, height - 150, x, grid_bottom)
        c.line(30, height - 150, 30, grid_bottom)
        c.line(30, grid_bottom, width - 30, grid_bottom)

        # --- 5. FIXED FOOTER POSITION ---
        footer_base_y = 230 # Shifted downwards
        
        # Tax Summary (Bottom Left)
        c.setFont("Helvetica-Bold", 9)
        c.drawString(40, footer_base_y, "TAX SUMMARY:")
        c.setFont("Helvetica", 9)
        c.drawString(40, footer_base_y - 15, f"CGST: Rs. {(total_gst_amt/2):.2f}")
        c.drawString(40, footer_base_y - 30, f"SGST: Rs. {(total_gst_amt/2):.2f}")

        # Totals (Bottom Right)
        trans = float(data.get('transport_cost', 0))
        other = float(data.get('other_cost', 0))
        grand_total = float(data.get('total', 0))

        c.drawRightString(width - 160, footer_base_y, "Items Total:")
        c.drawRightString(width - 40, footer_base_y, f"{subtotal_items:.2f}")
        c.drawRightString(width - 160, footer_base_y - 15, "Transport Charges (+):")
        c.drawRightString(width - 40, footer_base_y - 15, f"{trans:.2f}")
        c.drawRightString(width - 160, footer_base_y - 30, "Other Charges (+):")
        c.drawRightString(width - 40, footer_base_y - 30, f"{other:.2f}")

        # Grand Total Box
        c.setFillColor(colors.whitesmoke)
        c.rect(width - 240, footer_base_y - 60, 210, 25, fill=1)
        c.setFillColor(colors.black)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(width - 230, footer_base_y - 53, "GRAND TOTAL:")
        c.drawRightString(width - 40, footer_base_y - 53, f"Rs. {grand_total:.2f}")

        # Amount in Words
        try:
            amt_words = num2words(int(grand_total), lang='en_IN').capitalize()
            c.setFont("Helvetica-Oblique", 9)
            c.drawString(40, footer_base_y - 85, f"Amount in Words: {amt_words} Rupees Only")
        except: pass

        # Signature Section (Bottom Right)
        sig_y = 80
        c.setFont("Helvetica-Bold", 10)
        c.drawRightString(width - 40, sig_y + 20, f"For {SHOP_DETAILS['name']}")
        c.setDash(1, 2)
        c.line(width - 180, sig_y, width - 40, sig_y) # Signature Line
        c.setDash()
        c.setFont("Helvetica", 9)
        c.drawRightString(width - 65, sig_y - 15, "Authorized Signatory")

        c.save()
        buffer.seek(0)
        return send_file(buffer, as_attachment=True, download_name=f"Invoice_{data.get('bill_no')}.pdf", mimetype='application/pdf')

    except Exception as e:
        return jsonify({"error": str(e)}), 500





if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0', port=5000, debug=True)