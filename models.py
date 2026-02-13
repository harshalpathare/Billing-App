from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    hsn_code = db.Column(db.String(20), nullable=True)
    price = db.Column(db.Float, nullable=False)
    gst_rate = db.Column(db.Integer, default=0) # Rates like 0, 5, 12, 18