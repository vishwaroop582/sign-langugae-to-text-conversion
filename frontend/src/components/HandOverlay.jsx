import { useEffect, useRef, useCallback } from "react";

/**
 * Hand landmark connections for drawing skeleton
 */
const HAND_CONNECTIONS = [
  // Thumb
  [0, 1],
  [1, 2],
  [2, 3],
  [3, 4],
  // Index finger
  [0, 5],
  [5, 6],
  [6, 7],
  [7, 8],
  // Middle finger
  [0, 9],
  [9, 10],
  [10, 11],
  [11, 12],
  // Ring finger
  [0, 13],
  [13, 14],
  [14, 15],
  [15, 16],
  // Pinky
  [0, 17],
  [17, 18],
  [18, 19],
  [19, 20],
  // Palm
  [5, 9],
  [9, 13],
  [13, 17],
];

/**
 * Finger tip indices for highlighting
 */
const FINGER_TIPS = [4, 8, 12, 16, 20];

/**
 * Hand overlay component for visualizing landmarks
 */
function HandOverlay({
  landmarks,
  width = 640,
  height = 480,
  showConnections = true,
  showPoints = true,
  color = "#00ff88",
  pointSize = 6,
  lineWidth = 2,
}) {
  const canvasRef = useRef(null);

  // Draw landmarks on canvas
  const drawLandmarks = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    if (!landmarks || landmarks.length !== 21) return;

    // Scale landmarks to canvas size
    const scaledLandmarks = landmarks.map(([x, y, z]) => ({
      x: x * canvas.width,
      y: y * canvas.height,
      z: z,
    }));

    // Draw connections
    if (showConnections) {
      ctx.strokeStyle = color;
      ctx.lineWidth = lineWidth;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";

      HAND_CONNECTIONS.forEach(([start, end]) => {
        const startPoint = scaledLandmarks[start];
        const endPoint = scaledLandmarks[end];

        ctx.beginPath();
        ctx.moveTo(startPoint.x, startPoint.y);
        ctx.lineTo(endPoint.x, endPoint.y);
        ctx.stroke();
      });
    }

    // Draw points
    if (showPoints) {
      scaledLandmarks.forEach((point, index) => {
        const isTip = FINGER_TIPS.includes(index);
        const isWrist = index === 0;

        // Larger size for fingertips and wrist
        const size = isTip || isWrist ? pointSize * 1.5 : pointSize;

        // Different colors for different parts
        let pointColor = color;
        if (isWrist) {
          pointColor = "#ff6b6b";
        } else if (isTip) {
          pointColor = "#ffd93d";
        }

        // Draw point
        ctx.beginPath();
        ctx.arc(point.x, point.y, size, 0, Math.PI * 2);
        ctx.fillStyle = pointColor;
        ctx.fill();

        // Add glow effect
        ctx.beginPath();
        ctx.arc(point.x, point.y, size + 3, 0, Math.PI * 2);
        ctx.strokeStyle = pointColor;
        ctx.lineWidth = 1;
        ctx.globalAlpha = 0.5;
        ctx.stroke();
        ctx.globalAlpha = 1;
      });
    }
  }, [landmarks, color, pointSize, lineWidth, showConnections, showPoints]);

  // Redraw when landmarks change
  useEffect(() => {
    drawLandmarks();
  }, [drawLandmarks]);

  return (
    <canvas
      ref={canvasRef}
      width={width}
      height={height}
      className="camera-overlay absolute top-0 left-0 w-full h-full pointer-events-none"
      aria-hidden="true"
    />
  );
}

/**
 * SVG-based hand overlay (alternative implementation)
 */
export function HandOverlaySVG({
  landmarks,
  width = 640,
  height = 480,
  color = "#00ff88",
}) {
  if (!landmarks || landmarks.length !== 21) {
    return null;
  }

  // Scale landmarks
  const points = landmarks.map(([x, y]) => ({
    x: x * width,
    y: y * height,
  }));

  return (
    <svg
      width={width}
      height={height}
      className="camera-overlay absolute top-0 left-0 w-full h-full pointer-events-none"
      style={{ transform: "scaleX(-1)" }}
      aria-hidden="true"
    >
      {/* Connections */}
      <g className="landmark-connections">
        {HAND_CONNECTIONS.map(([start, end], index) => (
          <line
            key={index}
            x1={points[start].x}
            y1={points[start].y}
            x2={points[end].x}
            y2={points[end].y}
            stroke={color}
            strokeWidth="2"
            strokeLinecap="round"
          />
        ))}
      </g>

      {/* Points */}
      <g className="landmark-points">
        {points.map((point, index) => {
          const isTip = FINGER_TIPS.includes(index);
          const isWrist = index === 0;
          const radius = isTip || isWrist ? 8 : 5;
          const fill = isWrist ? "#ff6b6b" : isTip ? "#ffd93d" : color;

          return (
            <circle
              key={index}
              cx={point.x}
              cy={point.y}
              r={radius}
              fill={fill}
              stroke="white"
              strokeWidth="1"
            />
          );
        })}
      </g>
    </svg>
  );
}

export default HandOverlay;
