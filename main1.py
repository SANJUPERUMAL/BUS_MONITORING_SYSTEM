import cv2
import pandas as pd
import os
from ultralytics import YOLO
import numpy as np
import pytesseract
import re
import mysql.connector
from datetime import datetime

# Set the path for Tesseract OCR
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# Load the YOLO model
model = YOLO('best.pt')

# Function to handle mouse events (for debugging)
def RGB(event, x, y, flags, param):
    if event == cv2.EVENT_MOUSEMOVE:
        point = [x, y]
        print(point)

# Set up the OpenCV window and mouse callback
cv2.namedWindow('RGB')
cv2.setMouseCallback('RGB', RGB)

# Open the video file
cap = cv2.VideoCapture('kiot1.mp4')

# Load class names from a file
with open("coco1.txt", "r") as my_file:
    data = my_file.read()
class_list = data.split("\n")

# Define the area of interest for detection
area = [(8, 247), (2, 162), (1018, 171), (710, 251)]

# Initialize counters and data storage
count = 0
processed_numbers = set()
arrival_data = pd.DataFrame(columns=["NumberPlate", "Date", "Time"])
departure_data = pd.DataFrame(columns=["NumberPlate", "Date", "Time"])

# Create a filename based on the current date
today_date = datetime.now().strftime("%Y-%m-%d")
filename = f"car_plate_data_{today_date}.xlsx"

# Check if the file exists and load existing data
if os.path.exists(filename):
    existing_data = pd.read_excel(filename, sheet_name=None)

    # Load existing arrival and departure data
    if 'Arrivals' in existing_data:
        arrival_data = pd.concat([existing_data['Arrivals'], arrival_data], ignore_index=True)

    if 'Departures' in existing_data:
        departure_data = pd.concat([existing_data['Departures'], departure_data], ignore_index=True)

# Main processing loop
while True:
    ret, frame = cap.read()
    count += 1
    if count % 3 != 0:
        continue
    if not ret:
        break

    frame = cv2.resize(frame, (720, 1280))
    results = model.predict(frame)
    a = results[0].boxes.data
    px = pd.DataFrame(a).astype("float")

    for index, row in px.iterrows():
        x1 = int(row[0])
        y1 = int(row[1])
        x2 = int(row[2])
        y2 = int(row[3])

        d = int(row[5])
        c = class_list[d]
        cx = int(x1 + x2) // 2
        cy = int(y1 + y2) // 2
        result = cv2.pointPolygonTest(np.array(area, np.int32), ((cx, cy)), False)

        if result >= 0:
            crop = frame[y1:y2, x1:x2]

            # Enhanced preprocessing
            gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
            gray = cv2.bilateralFilter(gray, 11, 17, 75)
            gray = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)[1]

            # Use custom config for Tesseract to focus on digits only
            custom_config = r'--oem 3 --psm 8 outputbase digits'
            text = pytesseract.image_to_string(gray, config=custom_config).strip()

            # Validate that extracted text is only 1 or 2 digits
            plate_pattern = r'^[0-9]{1,2}$'
            if re.match(plate_pattern, text):
                text = text.lstrip('0')  # Remove leading zeros

                if text not in processed_numbers:
                    processed_numbers.add(text)
                    current_datetime = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    current_date = current_datetime.split()[0]
                    current_time = current_datetime.split()[1]

                    # Determine if it's an arrival or departure
                    if current_time < "12:00:00":
                        new_entry = pd.DataFrame([{"NumberPlate": text, "Date": current_date, "Time": current_time}])
                        arrival_data = pd.concat([arrival_data, new_entry], ignore_index=True)
                    else:
                        new_entry = pd.DataFrame([{"NumberPlate": text, "Date": current_date, "Time": current_time}])
                        departure_data = pd.concat([departure_data, new_entry], ignore_index=True)

            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 1)
            cv2.imshow('crop', crop)

    cv2.polylines(frame, [np.array(area, np.int32)], True, (255, 0, 0), 2)
    cv2.imshow("RGB", frame)
    if cv2.waitKey(1) & 0xFF == 27:
        break

cap.release()

# Save the updated data to the Excel file
with pd.ExcelWriter(filename, mode='w') as writer:
    arrival_data.to_excel(writer, sheet_name='Arrivals', index=False)
    departure_data.to_excel(writer, sheet_name='Departures', index=False)

cv2.destroyAllWindows()

# -------- MySQL Database Insertion --------

# Connect to MySQL
conn = mysql.connector.connect(
    host="localhost",
    user="root",
    password="Sanju@2004",
    database="bus_system"
)

cursor = conn.cursor()

# Read Excel File
df_arrival = pd.read_excel(filename, sheet_name="Arrivals")
df_departure = pd.read_excel(filename, sheet_name="Departures")

# Insert Arrival Data
for _, row in df_arrival.iterrows():
    sql = "INSERT INTO busrecords (NumberPlate, Date, Time, Status) VALUES (%s, %s, %s, %s)"
    values = (row["NumberPlate"], row["Date"], row["Time"], "Arrival")
    cursor.execute(sql, values)

# Insert Departure Data
for _, row in df_departure.iterrows():
    sql = "INSERT INTO busrecords (NumberPlate, Date, Time, Status) VALUES (%s, %s, %s, %s)"
    values = (row["NumberPlate"], row["Date"], row["Time"], "Departure")
    cursor.execute(sql, values)

# Commit and close
conn.commit()
cursor.close()
conn.close()

print("✅ Data successfully inserted into MySQL!")

