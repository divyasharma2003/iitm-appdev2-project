from celery import Celery
import pandas as pd
from models import db, Booking, Trek, User
from app import app

celery = Celery(
    'tasks',
    broker='redis://localhost:6379/0',
    backend='redis://localhost:6379/0'
)

@celery.task
def export_user_booking_csv(user_id):
    with app.app_context():
        bookings = Booking.query.filter_by(user_id=user_id).all()
        data = []
        for b in bookings:
            trek = Trek.query.get(b.trek_id)
            data.append({
                'Booking ID': b.id,
                'Trek Name': trek.name if trek else 'N/A',
                'Location': trek.location if trek else 'N/A',
                'Status': b.status,
                'Date': b.booking_date
            })
        
        df = pd.DataFrame(data)
        filename = f"static/exports/booking_history_user_{user_id}.csv"
        df.to_csv(filename, index=False)
        return {'status': 'Completed', 'file_path': filename}