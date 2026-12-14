# SignSpeak - AI Sign Language to Text Platform

Real-time ASL & BSL sign language detection and text conversion using MediaPipe and deep learning.

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/python-3.9+-blue.svg)
![React](https://img.shields.io/badge/react-18.2-blue.svg)

## 🎯 Features

- **Real-time Detection**: Live camera feed with instant gesture recognition
- **Multi-language Support**: American Sign Language (ASL) & British Sign Language (BSL)
- **Hand Landmark Visualization**: See hand tracking overlay in real-time
- **Sentence Formation**: Auto-spacing and word building from detected signs
- **History Tracking**: Firebase-backed detection history
- **Accessibility**: High contrast mode, keyboard navigation, screen reader support
- **Mobile Responsive**: Works on desktop and mobile devices

## 🛠️ Tech Stack

### Backend

- **FastAPI** - High-performance Python web framework
- **MediaPipe** - Google's ML solution for hand landmark detection
- **WebSocket** - Real-time bidirectional communication
- **Firebase Admin** - Authentication and data storage
- **TensorFlow** - CNN training and inference on raw images

### Frontend

- **React 18** - UI library with hooks
- **Vite** - Fast build tool and dev server
- **Tailwind CSS** - Utility-first CSS framework
- **WebRTC** - Camera access and video streaming

## 📁 Project Structure

```
Vishwaroop/
├── backend/
│   ├── main.py              # FastAPI entry point
│   ├── websocket.py         # WebSocket handler with frame sampling
│   ├── mediapipe_utils.py   # Hand detection utilities
│   ├── firebase.py          # Firebase integration
│   ├── requirements.txt     # Python dependencies
│   ├── .env.example         # Environment template
│   └── model/
│       ├── __init__.py
│       ├── gesture_classifier.py  # Gesture classification
│       ├── train_classifier.py    # Landmark-based training (optional)
│       ├── train_cnn.py           # CNN training (raw images)
│       ├── gesture_model.keras    # Trained CNN model (generated)
│       └── gesture_labels.json    # CNN labels (generated)
│
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    ├── tailwind.config.js
    ├── .env.example
    └── src/
        ├── main.jsx
        ├── App.jsx
        ├── index.css
        ├── components/
        │   ├── CameraCapture.jsx
        │   ├── HandOverlay.jsx
        │   ├── TextOutputPanel.jsx
        │   ├── LanguageToggle.jsx
        │   ├── HistoryPanel.jsx
        │   └── ConnectionStatus.jsx
        ├── hooks/
        │   ├── useCamera.js
        │   └── useWebSocket.js
        └── services/
            ├── api.js
            └── firebase.js
```

## 🚀 Quick Start

### Prerequisites

- Python 3.9+
- Node.js 18+
- npm or yarn

### Backend Setup

```bash
# Navigate to backend
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment file
cp .env.example .env

# Start server
python main.py
```

### Full Setup Commands (Copy/Paste)

```bash
# Backend
cd /Users/ayushsrivastava/Projects/Vishwaroop/backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

# Train CNN (optional but recommended)
./venv/bin/python -m model.train_cnn

# Run backend
./venv/bin/python main.py
```

```bash
# Frontend (new terminal)
cd /Users/ayushsrivastava/Projects/Vishwaroop/frontend
npm install
cp .env.example .env
npm run dev
```

The backend will start at `http://localhost:8000`

### Frontend Setup

```bash
# Navigate to frontend
cd frontend

# Install dependencies
npm install

# Copy environment file
cp .env.example .env

# Start dev server
npm run dev
```

The frontend will start at `http://localhost:5173`

### Train the CNN Model (Recommended)

Run this after the dataset is available in `DATASET-2/` (letters only, excluding J and Z):

```bash
cd backend
./venv/bin/python -m model.train_cnn
```

If validation accuracy ≥ 85%, the model and labels are saved to:

- `backend/model/gesture_model.keras`
- `backend/model/gesture_labels.json`

## 🔧 Configuration

### Backend Environment Variables

| Variable                    | Description                      | Default                        |
| --------------------------- | -------------------------------- | ------------------------------ |
| `HOST`                      | Server host                      | `0.0.0.0`                      |
| `PORT`                      | Server port                      | `8000`                         |
| `DEBUG`                     | Enable debug mode                | `true`                         |
| `FIREBASE_CREDENTIALS_PATH` | Path to Firebase credentials     | `./firebase-credentials.json`  |
| `MODEL_PATH`                | Path to MediaPipe model          | `./model/hand_landmarker.task` |
| `CONFIDENCE_THRESHOLD`      | Minimum confidence for detection | `0.5`                          |
| `CNN_MODEL_PATH`            | Path to CNN model                | `./model/gesture_model.keras`  |
| `CNN_LABELS_PATH`           | Path to CNN labels               | `./model/gesture_labels.json`  |

### Frontend Environment Variables

| Variable          | Description            | Default                         |
| ----------------- | ---------------------- | ------------------------------- |
| `VITE_API_URL`    | Backend API URL        | `http://localhost:8000`         |
| `VITE_WS_URL`     | WebSocket URL          | `ws://localhost:8000/ws/detect` |
| `VITE_FIREBASE_*` | Firebase configuration | (optional)                      |

## 📡 API Endpoints

### REST Endpoints

| Method | Endpoint       | Description                      |
| ------ | -------------- | -------------------------------- |
| GET    | `/`            | API information                  |
| GET    | `/health`      | Health check                     |
| GET    | `/languages`   | Supported languages and gestures |
| POST   | `/detect-sign` | Single image detection           |

### WebSocket Endpoint

| Endpoint     | Description                |
| ------------ | -------------------------- |
| `/ws/detect` | Real-time detection stream |

#### WebSocket Protocol

**Client → Server:**

- Binary: JPEG frame data
- JSON: `{ "type": "config", "language": "ASL" }`

**Server → Client:**

```json
{
  "type": "detection",
  "detected": true,
  "gesture": "A",
  "confidence": 0.95,
  "handedness": "Right",
  "landmarks": [[x, y, z], ...],
  "frame_number": 123,
  "timestamp": 1234567890.123
}
```

## 🎨 Supported Gestures

### ASL (American Sign Language)

- **Alphabet**: A–I, K–Y (J and Z excluded; motion-based)
- **Words**: Hello, Thank You, Yes, No, Please, Sorry, Help, Love, Friend, Good, Bad, More, Done, Wait

### BSL (British Sign Language)

- **Alphabet**: A–I, K–Y (J and Z excluded; motion-based)
- **Words**: Hello, Thank You, Yes, No, Please, Sorry, Help, Good, Bad, Name, What, Where, When, Who, Why

## 🔒 Firebase Setup (Optional)

1. Create a Firebase project at [Firebase Console](https://console.firebase.google.com)
2. Enable Authentication (Anonymous sign-in)
3. Enable Firestore Database
4. Download service account key
5. Place as `firebase-credentials.json` in backend folder
6. Add web config to frontend `.env`

## 🧪 Development

### Running Tests

```bash
# Backend
cd backend
pytest

# Frontend
cd frontend
npm test
```

### Building for Production

```bash
# Frontend
cd frontend
npm run build
```

## 📈 Performance

- **Frame Rate**: 30 FPS capture, 10 FPS processing (every 3rd frame)
- **Latency**: < 100ms end-to-end
- **MediaPipe**: ~12-17ms per frame processing

## 🗺️ Roadmap

### Phase 1 (Current)

- [x] Single-hand detection
- [x] ASL alphabet recognition
- [x] Real-time WebSocket streaming
- [x] Basic gesture classification
- [x] Firebase anonymous auth

### Phase 2 (Planned)

- [ ] Two-hand detection for BSL
- [x] Trained CNN model integration (raw images)
- [ ] Dynamic gesture recognition (motion)
- [ ] Speech synthesis output
- [ ] User profiles

### Phase 3 (Future)

- [ ] Sign learning mode (flashcards)
- [ ] Model fine-tuning panel
- [ ] Progress tracking
- [ ] Community gesture contributions

## 🤝 Contributing

Contributions are welcome! Please read our contributing guidelines first.

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- [MediaPipe](https://mediapipe.dev/) - Hand landmark detection
- [FastAPI](https://fastapi.tiangolo.com/) - Backend framework
- [React](https://reactjs.org/) - Frontend library
- [Tailwind CSS](https://tailwindcss.com/) - Styling
- [Lucide Icons](https://lucide.dev/) - Icon library
