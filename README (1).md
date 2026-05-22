# Urban Security and Monitoring System Using YOLO and DeepSORT

## Overview

This project presents an intelligent urban security and traffic monitoring system developed using computer vision and deep learning technologies. The system combines YOLO object detection, DeepSORT multi-object tracking, event analysis, and a backend/frontend monitoring architecture to monitor urban environments in real time.

The system is capable of detecting and tracking:

- Pedestrians
- People
- Cars
- Vans
- Trucks
- Buses
- Motorcycles
- Tricycles
- Other moving urban objects

The project was designed for smart-city surveillance, UAV/drone monitoring, traffic analytics, and urban security applications.

---

# Aim of the Project

The main aim of this project is to develop a real-time intelligent urban monitoring system capable of:

- Detecting and tracking multiple moving objects in urban environments
- Maintaining object identities using DeepSORT tracking
- Monitoring traffic and pedestrian activities
- Generating intelligent security and traffic alerts
- Providing real-time visual analytics through a frontend dashboard
- Supporting smart-city decision-making and urban safety monitoring

The project also aims to demonstrate how artificial intelligence and computer vision can improve urban surveillance systems beyond traditional CCTV monitoring.

---

# System Architecture

```text
Video/UAV Feed
      ↓
OpenCV Frame Processing
      ↓
YOLO Object Detection
      ↓
DeepSORT Object Tracking
      ↓
Event Analysis Engine
      ↓
Alert Generation
      ↓
FastAPI Backend
      ↓
SQLite Database
      ↓
Frontend Monitoring Dashboard
```

---

# Technologies Used

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| OpenCV | Video and image processing |
| YOLO | Real-time object detection |
| DeepSORT | Multi-object tracking and ID assignment |
| PyTorch | Deep learning framework |
| NumPy | Numerical and matrix operations |
| Pandas | Data handling and analytics |
| FastAPI | Backend API framework |
| Uvicorn | Backend server |
| SQLite | Database storage |
| Next.js | Frontend dashboard |

---

# Key Features

## Object Detection
The system detects multiple urban objects in real time using YOLO.

## Object Tracking
DeepSORT assigns unique IDs to detected objects and tracks their movement across frames.

## Event Analysis
The system analyses object behaviour to identify suspicious or important events.

## Intelligent Alerts
The system generates alerts such as:

- Restricted zone intrusion
- Wrong-way vehicle movement
- Traffic congestion
- Illegal parking
- Crowd gathering
- Loitering detection
- Pedestrian near moving vehicle
- Vehicle entering pedestrian zone

## Frontend Dashboard
The frontend provides:

- Real-time video monitoring
- Active alerts
- Object statistics
- Zone analytics
- Event history
- Intelligent feedback and recommendations

---

# Results

The developed system successfully demonstrated the ability to:

- Detect multiple urban objects accurately in real time
- Track moving objects using persistent IDs
- Monitor object movement and behaviour across video frames
- Generate rule-based security and traffic alerts
- Provide analytical feedback for urban monitoring scenarios
- Support intelligent traffic and surveillance applications

The integration of YOLO and DeepSORT improved the reliability of object tracking and enabled behaviour-based event analysis.

The frontend dashboard successfully visualized:

- Live detections
- Object tracking
- Alert notifications
- Urban activity analytics
- Event summaries

The system also demonstrated the practical use of artificial intelligence for smart-city monitoring and security applications.

---

# Conclusion

This project successfully developed an intelligent urban security and monitoring system using YOLO object detection and DeepSORT tracking.

The system demonstrated the ability to detect, track, and analyse multiple urban objects in real time while generating meaningful alerts and analytics for security and traffic management.

The integration of computer vision, deep learning, and backend/frontend technologies created a scalable smart-monitoring framework suitable for:

- Smart cities
- UAV surveillance
- Traffic monitoring
- Security systems
- Intelligent transportation systems

Future improvements may include:

- Speed estimation
- Facial recognition integration
- Heatmap analytics
- Multi-camera tracking
- Cloud deployment
- GPS integration
- AI-based anomaly detection
- Real-time mobile notifications

Overall, the project demonstrates the effectiveness of AI-driven urban monitoring systems for improving urban safety, surveillance, and intelligent traffic management.

---

# Future Work

Potential future developments include:

- Integration with live drone/UAV feeds
- Multi-camera tracking support
- Edge deployment on NVIDIA Jetson devices
- Real-time cloud analytics
- Advanced anomaly detection using deep learning
- Smart traffic prediction systems
- Automated emergency response integration

---

# Authors

- Abduljabar Oyeleke
- Ramon
- Fabrice
