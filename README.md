# CAMDET – Real-Time Object Detection System

## About the Project

CAMDET is a camera-based object detection and classification system developed using Python and YOLO.

The application detects and identifies objects in real time through a camera and provides a dashboard to monitor detection activities.

## Features

- User Registration and Login
- Secure User Authentication
- Real-Time Object Detection
- Camera Integration
- Object Classification
- Living and Non-Living Object Categories
- Object Counting
- Detection History
- Analytics Dashboard
- Detection Session Management

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend Programming |
| Flask | Web Framework |
| YOLOv8 | Object Detection |
| OpenCV | Camera Integration |
| MySQL | Database Management |
| HTML & CSS | Frontend Development |
| PyMySQL | Database Connectivity |

## Project Structure

```text
CAMDET/
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── templates/
├── static/
└── 
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone YOUR_REPOSITORY_URL
cd CAMDET
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file using `.env.example` as a reference.

Add your Flask secret key and MySQL database credentials.

### 5. Configure MySQL

Create the `camdet` database and configure the required tables before running the application.

### 6. Run the Application

```bash
python app.py
```

Open the local URL displayed in your terminal.

## Future Enhancements

- Advanced Detection Analytics
- Improved Object Classification
- Detection Report Generation
- Cloud Database Integration

## Developer

Developed as a student project to explore real-time computer vision and AI-based object detection.