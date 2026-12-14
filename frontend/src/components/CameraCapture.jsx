import { useEffect, useRef, useCallback } from "react";
import { Camera, CameraOff, AlertTriangle } from "lucide-react";

/**
 * Camera capture component with video stream and controls
 */
function CameraCapture({
  videoRef,
  canvasRef,
  isStreaming,
  cameraReady,
  error,
  isLowLight,
  onStart,
  onStop,
  children,
}) {
  return (
    <div className="camera-container relative bg-base-300 rounded-2xl overflow-hidden">
      {/* Video element */}
      <video
        ref={videoRef}
        className="camera-video w-full h-full object-cover"
        autoPlay
        playsInline
        muted
      />

      {/* Hidden canvas for frame capture */}
      <canvas ref={canvasRef} className="hidden" />

      {/* Overlay for landmarks (children slot) */}
      {children}

      {/* Low light warning */}
      {isLowLight && isStreaming && (
        <div className="absolute top-4 left-4 right-4">
          <div className="alert alert-warning py-2 text-sm">
            <AlertTriangle className="w-5 h-5" />
            <span>Low light detected - detection may be less accurate</span>
          </div>
        </div>
      )}

      {/* Camera controls */}
      <div className="absolute bottom-4 left-0 right-0 z-20 flex justify-center gap-4">
        {!isStreaming ? (
          <button
            onClick={onStart}
            className="btn btn-primary btn-wide shadow-lg"
            aria-label="Start camera"
          >
            <Camera className="w-5 h-5" />
            Start Camera
          </button>
        ) : (
          <button
            onClick={onStop}
            className="btn btn-error btn-wide shadow-lg"
            aria-label="Stop camera"
          >
            <CameraOff className="w-5 h-5" />
            Stop Camera
          </button>
        )}
      </div>

      {/* Error overlay */}
      {error && (
        <div className="absolute inset-0 z-30 bg-base-300/95 flex flex-col items-center justify-center p-6 text-center">
          <div className="w-16 h-16 mb-4 rounded-full bg-error/15 flex items-center justify-center">
            <CameraOff className="w-8 h-8 text-error" />
          </div>
          <h3 className="text-lg font-semibold mb-2">Camera Error</h3>
          <p className="opacity-70 max-w-xs">{error}</p>
          <button onClick={onStart} className="btn btn-primary btn-sm mt-4">
            Try Again
          </button>
        </div>
      )}

      {/* Placeholder when camera is off */}
      {!isStreaming && !error && (
        <div className="absolute inset-0 z-0 pointer-events-none bg-base-300 flex flex-col items-center justify-center">
          <div className="w-16 h-16 mb-3 rounded-full bg-primary/15 flex items-center justify-center">
            <Camera className="w-8 h-8 text-primary" />
          </div>
          <p className="opacity-70 text-center max-w-xs">
            Click “Start Camera” to begin sign language detection
          </p>
        </div>
      )}

      {/* Recording indicator */}
      {isStreaming && cameraReady && (
        <div className="absolute top-4 right-4 badge badge-error gap-2">
          <span className="w-2 h-2 rounded-full bg-error-content" />
          LIVE
        </div>
      )}
    </div>
  );
}

export default CameraCapture;
