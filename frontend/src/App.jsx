import { useState, useEffect, useCallback, useRef } from "react";
import { Sun, Moon, HelpCircle, Github, Menu, X } from "lucide-react";

import CameraCapture from "./components/CameraCapture";
import HandOverlay from "./components/HandOverlay";
import TextOutputPanel from "./components/TextOutputPanel";
import LanguageToggle from "./components/LanguageToggle";
import HistoryPanel from "./components/HistoryPanel";
import ConnectionStatus from "./components/ConnectionStatus";

import useCamera from "./hooks/useCamera";
import useWebSocket from "./hooks/useWebSocket";
import useFirebase from "./services/firebase";

import { getLanguages, checkHealth } from "./services/api";

function App() {
  const [isDark, setIsDark] = useState(true);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  const [language, setLanguage] = useState("ASL");
  const [isDetecting, setIsDetecting] = useState(false);
  const [currentDetection, setCurrentDetection] = useState(null);
  const [supportedGestures, setSupportedGestures] = useState(null);
  const [apiStatus, setApiStatus] = useState(null);

  const frameIntervalRef = useRef(null);

  const {
    videoRef,
    canvasRef,
    isStreaming,
    cameraReady,
    error: cameraError,
    isLowLight,
    startCamera,
    stopCamera,
    captureFrame,
    getVideoDimensions,
  } = useCamera();

  const {
    status: wsStatus,
    isConnected,
    lastMessage,
    error: wsError,
    connect: wsConnect,
    disconnect: wsDisconnect,
    sendFrame,
    updateConfig,
  } = useWebSocket();

  const { history, signIn, saveDetection, loadHistory, clearHistory } =
    useFirebase();

  useEffect(() => {
    checkHealth().then(setApiStatus);
    getLanguages().then((data) => {
      if (data?.gestures) {
        setSupportedGestures(data.gestures);
      }
    });
    signIn();
    loadHistory();
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", isDark);
    document.documentElement.setAttribute(
      "data-theme",
      isDark ? "signdark" : "signlight",
    );
  }, [isDark]);

  useEffect(() => {
    if (lastMessage?.type === "detection") {
      setCurrentDetection(lastMessage);

      if (
        lastMessage.detected &&
        lastMessage.confidence >= 0.7 &&
        lastMessage.gesture
      ) {
        saveDetection({
          gesture: lastMessage.gesture,
          confidence: lastMessage.confidence,
          language: lastMessage.language || language,
        });
      }
    }
  }, [lastMessage, language, saveDetection]);

  const startDetection = useCallback(async () => {
    await startCamera();
    wsConnect();
    setIsDetecting(true);
  }, [startCamera, wsConnect]);

  const stopDetection = useCallback(() => {
    if (frameIntervalRef.current) {
      clearInterval(frameIntervalRef.current);
      frameIntervalRef.current = null;
    }
    stopCamera();
    wsDisconnect();
    setIsDetecting(false);
    setCurrentDetection(null);
  }, [stopCamera, wsDisconnect]);

  useEffect(() => {
    if (isStreaming && cameraReady && isConnected) {
      frameIntervalRef.current = setInterval(async () => {
        const blob = await captureFrame();
        if (blob) {
          sendFrame(blob);
        }
      }, 33);
    }

    return () => {
      if (frameIntervalRef.current) {
        clearInterval(frameIntervalRef.current);
        frameIntervalRef.current = null;
      }
    };
  }, [isStreaming, cameraReady, isConnected, captureFrame, sendFrame]);

  const handleLanguageChange = useCallback(
    (newLang) => {
      setLanguage(newLang);
      if (isConnected) {
        updateConfig({ language: newLang });
      }
    },
    [isConnected, updateConfig],
  );

  const handleClearText = useCallback(() => {
    setCurrentDetection(null);
  }, []);

  const dimensions = getVideoDimensions();

  return (
    <div className="min-h-screen bg-base-100 text-base-content">
      <a href="#main-content" className="sr-only focus:not-sr-only">
        Skip to main content
      </a>

      <header className="sticky top-0 z-50 bg-base-100/80 backdrop-blur border-b border-base-200">
        <div className="navbar max-w-7xl mx-auto px-4">
          <div className="flex-1 gap-3">
            <div className="avatar">
              <div className="w-10 rounded-xl bg-primary text-primary-content grid place-items-center">
                <span className="text-xl">🤟</span>
              </div>
            </div>
            <div>
              <h1 className="text-lg font-bold">SignSpeak</h1>
              <p className="text-xs opacity-70 hidden sm:block">
                ASL & BSL to Text
              </p>
            </div>
          </div>

          <div className="hidden md:flex items-center gap-3">
            <ConnectionStatus status={wsStatus} error={wsError} />
            <button
              onClick={() => setIsDark(!isDark)}
              className="btn btn-ghost btn-circle"
              aria-label="Toggle theme"
            >
              {isDark ? (
                <Sun className="w-5 h-5" />
              ) : (
                <Moon className="w-5 h-5" />
              )}
            </button>
            <a
              href="https://github.com"
              target="_blank"
              rel="noopener noreferrer"
              className="btn btn-ghost btn-circle"
              aria-label="View on GitHub"
            >
              <Github className="w-5 h-5" />
            </a>
          </div>

          <button
            onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
            className="md:hidden btn btn-ghost btn-circle"
            aria-label="Toggle menu"
          >
            {isMobileMenuOpen ? (
              <X className="w-6 h-6" />
            ) : (
              <Menu className="w-6 h-6" />
            )}
          </button>
        </div>

        {isMobileMenuOpen && (
          <div className="md:hidden border-t border-base-200">
            <div className="max-w-7xl mx-auto px-4 py-4 space-y-3">
              <ConnectionStatus status={wsStatus} error={wsError} />
              <div className="flex gap-2">
                <button
                  onClick={() => setIsDark(!isDark)}
                  className="btn btn-outline btn-sm flex-1"
                >
                  {isDark ? "Light" : "Dark"} Mode
                </button>
                <a
                  href="https://github.com"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn btn-outline btn-sm flex-1"
                >
                  GitHub
                </a>
              </div>
            </div>
          </div>
        )}
      </header>

      <main id="main-content" className="max-w-7xl mx-auto px-4 py-8">
        <div className="mb-6">
          <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3">
            <div>
              <h2 className="text-2xl font-bold">Real-time Sign Detection</h2>
              <p className="opacity-70">
                Single-hand static ASL letters with live feedback
              </p>
            </div>
            <div className="flex items-center gap-2">
              <div className="badge badge-outline">ASL & BSL</div>
              <div className="badge badge-outline">WebSocket</div>
              <div className="badge badge-outline">MediaPipe</div>
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-6">
            <div className="card bg-base-200 shadow-sm">
              <div className="card-body p-4 sm:p-6">
                <CameraCapture
                  videoRef={videoRef}
                  canvasRef={canvasRef}
                  isStreaming={isStreaming}
                  cameraReady={cameraReady}
                  error={cameraError}
                  isLowLight={isLowLight}
                  onStart={startDetection}
                  onStop={stopDetection}
                >
                  {currentDetection?.landmarks && (
                    <HandOverlay
                      landmarks={currentDetection.landmarks}
                      width={dimensions.width}
                      height={dimensions.height}
                    />
                  )}
                </CameraCapture>
              </div>
            </div>

            <TextOutputPanel
              currentGesture={currentDetection?.gesture}
              confidence={currentDetection?.confidence || 0}
              isDetecting={isDetecting && isConnected}
              onClear={handleClearText}
            />
          </div>

          <div className="space-y-6">
            <div className="card bg-base-200 shadow-sm">
              <div className="card-body">
                <LanguageToggle
                  currentLanguage={language}
                  onLanguageChange={handleLanguageChange}
                  supportedGestures={supportedGestures}
                />
              </div>
            </div>

            {apiStatus && (
              <div className="card bg-base-200 shadow-sm">
                <div className="card-body">
                  <h3 className="font-semibold">System Status</h3>
                  <div className="space-y-2">
                    {Object.entries(apiStatus.services || {}).map(
                      ([service, status]) => (
                        <div
                          key={service}
                          className="flex items-center justify-between"
                        >
                          <span className="capitalize opacity-80">
                            {service}
                          </span>
                          <span
                            className={`badge ${status ? "badge-success" : "badge-error"} badge-outline`}
                          >
                            {status ? "OK" : "Down"}
                          </span>
                        </div>
                      ),
                    )}
                  </div>
                </div>
              </div>
            )}

            <HistoryPanel history={history} onClear={clearHistory} />

            <div className="card bg-base-200 shadow-sm">
              <div className="card-body">
                <div className="flex items-center gap-2">
                  <HelpCircle className="w-5 h-5 text-primary" />
                  <h3 className="font-semibold">Quick Tips</h3>
                </div>
                <ul className="mt-2 space-y-2 text-sm opacity-80">
                  <li>Position your hand clearly in frame</li>
                  <li>Ensure good lighting for best results</li>
                  <li>Hold gestures steady for 1–2 seconds</li>
                  <li>Keep hand at medium distance from camera</li>
                </ul>
              </div>
            </div>
          </div>
        </div>
      </main>

      <footer className="py-8 border-t border-base-200">
        <div className="max-w-7xl mx-auto px-4 text-center">
          <p className="text-sm opacity-70">
            SignSpeak — AI-Powered Sign Language Detection
          </p>
          <p className="text-xs opacity-50 mt-1">MediaPipe • FastAPI • React</p>
        </div>
      </footer>
    </div>
  );
}

export default App;
