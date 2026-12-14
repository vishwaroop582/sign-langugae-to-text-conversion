import { useState, useCallback, useEffect, useRef } from "react";
import { Copy, Check, Trash2, Volume2 } from "lucide-react";

/**
 * Text output panel showing recognized gestures and formed sentences
 */
function TextOutputPanel({
  currentGesture,
  confidence,
  isDetecting,
  onClear,
  onSpeak,
}) {
  const [text, setText] = useState("");
  const [copied, setCopied] = useState(false);
  const [lastGesture, setLastGesture] = useState(null);
  const [gestureCount, setGestureCount] = useState(0);
  const textRef = useRef(null);

  // Minimum confidence to add gesture
  const minConfidence = 0.7;
  // Gestures that add a space
  const spaceGestures = ["SPACE", " ", "_"];
  // Gestures that are full words
  const wordGestures = [
    "Hello",
    "Thank You",
    "Yes",
    "No",
    "Please",
    "Sorry",
    "Help",
    "Love",
    "Friend",
    "Good",
    "Bad",
    "I Love You",
  ];

  // Handle new gesture detection
  useEffect(() => {
    if (!currentGesture || confidence < minConfidence) return;

    // Require gesture to be stable (detected multiple times)
    if (currentGesture === lastGesture) {
      setGestureCount((prev) => prev + 1);
    } else {
      setLastGesture(currentGesture);
      setGestureCount(1);
    }
  }, [currentGesture, confidence, lastGesture]);

  // Add gesture to text after it's been stable
  useEffect(() => {
    if (gestureCount === 3 && lastGesture) {
      addGestureToText(lastGesture);
      setGestureCount(0); // Reset to allow same gesture again after a pause
    }
  }, [gestureCount, lastGesture]);

  // Add gesture to text with auto-spacing
  const addGestureToText = useCallback((gesture) => {
    setText((prev) => {
      let newText = prev;

      if (spaceGestures.includes(gesture)) {
        // Add space
        return prev + " ";
      }

      if (wordGestures.includes(gesture)) {
        // Add word with space before if needed
        const needsSpace = prev.length > 0 && !prev.endsWith(" ");
        return prev + (needsSpace ? " " : "") + gesture;
      }

      // Single character (letter/number)
      return prev + gesture;
    });
  }, []);

  // Copy text to clipboard
  const copyToClipboard = useCallback(async () => {
    if (!text) return;

    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) {
      console.error("Failed to copy:", err);
    }
  }, [text]);

  // Clear text
  const handleClear = useCallback(() => {
    setText("");
    setLastGesture(null);
    setGestureCount(0);
    onClear?.();
  }, [onClear]);

  // Add space manually
  const addSpace = useCallback(() => {
    setText((prev) => prev + " ");
  }, []);

  // Backspace
  const handleBackspace = useCallback(() => {
    setText((prev) => prev.slice(0, -1));
  }, []);

  // Speak text (if speech synthesis available)
  const speakText = useCallback(() => {
    if (!text || !window.speechSynthesis) return;

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = 0.9;
    window.speechSynthesis.speak(utterance);
    onSpeak?.(text);
  }, [text, onSpeak]);

  // Get confidence color
  const getConfidenceColor = () => {
    if (confidence >= 0.8) return "bg-green-500";
    if (confidence >= 0.6) return "bg-yellow-500";
    return "bg-red-500";
  };

  return (
    <div className="card bg-base-200 shadow-sm">
      <div className="card-body">
        {/* Current Detection */}
        <div className="mb-6">
          <h3 className="text-sm font-medium opacity-70 mb-2">
            Current Detection
          </h3>
          <div className="flex items-center gap-4">
            <div className="text-5xl font-bold min-h-[4rem] flex items-center">
              {isDetecting && currentGesture ? (
                <span>{currentGesture}</span>
              ) : (
                <span className="opacity-50 text-2xl">No gesture</span>
              )}
            </div>

            {/* Confidence meter */}
            {isDetecting && confidence > 0 && (
              <div className="flex-1 max-w-[200px]">
                <div className="flex justify-between text-xs opacity-70 mb-1">
                  <span>Confidence</span>
                  <span>{Math.round(confidence * 100)}%</span>
                </div>
                <div className="h-2 bg-base-300 rounded-full overflow-hidden">
                  <div
                    className={`h-full ${getConfidenceColor()} transition-all duration-300`}
                    style={{ width: `${confidence * 100}%` }}
                  />
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Recognized Text */}
        <div className="mb-4">
          <div className="flex items-center justify-between mb-2">
            <h3 className="text-sm font-medium opacity-70">Recognized Text</h3>
            <span className="text-xs opacity-60">{text.length} characters</span>
          </div>

          <div
            ref={textRef}
            className="text-output min-h-[120px] p-4 bg-base-100 rounded-xl text-xl leading-relaxed border border-base-300"
            role="textbox"
            aria-label="Recognized text output"
            aria-readonly="true"
          >
            {text || (
              <span className="opacity-50 text-base">
                Detected signs will appear here...
              </span>
            )}
            {text && (
              <span className="inline-block w-0.5 h-6 bg-primary ml-1" />
            )}
          </div>
        </div>

        {/* Action buttons */}
        <div className="flex flex-wrap gap-2">
          <button
            onClick={addSpace}
            className="btn btn-sm btn-ghost"
            aria-label="Add space"
          >
            <span className="w-4 h-4 border border-current rounded" />
            Space
          </button>

          <button
            onClick={handleBackspace}
            className="btn btn-sm btn-ghost"
            aria-label="Backspace"
          >
            ← Delete
          </button>

          <button
            onClick={copyToClipboard}
            disabled={!text}
            className="btn btn-sm btn-primary"
            aria-label="Copy to clipboard"
          >
            {copied ? (
              <>
                <Check className="w-4 h-4" />
                Copied!
              </>
            ) : (
              <>
                <Copy className="w-4 h-4" />
                Copy
              </>
            )}
          </button>

          {window.speechSynthesis && (
            <button
              onClick={speakText}
              disabled={!text}
              className="btn btn-sm btn-secondary"
              aria-label="Speak text"
            >
              <Volume2 className="w-4 h-4" />
              Speak
            </button>
          )}

          <button
            onClick={handleClear}
            disabled={!text}
            className="btn btn-sm btn-ghost text-error ml-auto"
            aria-label="Clear text"
          >
            <Trash2 className="w-4 h-4" />
            Clear
          </button>
        </div>
      </div>
    </div>
  );
}

export default TextOutputPanel;
