import { useState, useRef, useCallback, useEffect } from 'react'

/**
 * Custom hook for WebRTC camera capture
 * Provides camera stream management and frame capture functionality
 */
export function useCamera() {
  const videoRef = useRef(null)
  const canvasRef = useRef(null)
  const streamRef = useRef(null)
  
  const [isStreaming, setIsStreaming] = useState(false)
  const [error, setError] = useState(null)
  const [isLowLight, setIsLowLight] = useState(false)
  const [cameraReady, setCameraReady] = useState(false)

  /**
   * Start the camera stream
   */
  const startCamera = useCallback(async () => {
    try {
      setError(null)
      
      // Request camera access
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          width: { ideal: 640, max: 1280 },
          height: { ideal: 480, max: 720 },
          facingMode: 'user', // Front camera
          frameRate: { ideal: 30, max: 30 }
        },
        audio: false
      })
      
      streamRef.current = stream
      
      if (videoRef.current) {
        videoRef.current.srcObject = stream
        
        videoRef.current.onloadedmetadata = () => {
          videoRef.current.play()
            .then(() => {
              setIsStreaming(true)
              setCameraReady(true)
            })
            .catch(err => {
              setError(`Failed to play video: ${err.message}`)
            })
        }
      }
      
    } catch (err) {
      let errorMessage = 'Camera access denied'
      
      if (err.name === 'NotAllowedError') {
        errorMessage = 'Camera permission denied. Please allow camera access.'
      } else if (err.name === 'NotFoundError') {
        errorMessage = 'No camera found. Please connect a camera.'
      } else if (err.name === 'NotReadableError') {
        errorMessage = 'Camera is in use by another application.'
      } else if (err.name === 'OverconstrainedError') {
        errorMessage = 'Camera does not meet requirements.'
      } else {
        errorMessage = err.message || 'Failed to access camera'
      }
      
      setError(errorMessage)
      setIsStreaming(false)
    }
  }, [])

  /**
   * Stop the camera stream
   */
  const stopCamera = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach(track => {
        track.stop()
      })
      streamRef.current = null
    }
    
    if (videoRef.current) {
      videoRef.current.srcObject = null
    }
    
    setIsStreaming(false)
    setCameraReady(false)
  }, [])

  /**
   * Capture a single frame as JPEG blob
   */
  const captureFrame = useCallback(() => {
    if (!videoRef.current || !canvasRef.current || !cameraReady) {
      return null
    }
    
    const video = videoRef.current
    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d')
    
    // Set canvas dimensions to match video
    canvas.width = video.videoWidth
    canvas.height = video.videoHeight
    
    // Draw current video frame
    ctx.drawImage(video, 0, 0)
    
    // Check for low light conditions
    checkLightLevel(ctx, canvas.width, canvas.height)
    
    // Return as promise that resolves to blob
    return new Promise((resolve) => {
      canvas.toBlob(resolve, 'image/jpeg', 0.8)
    })
  }, [cameraReady])

  /**
   * Check if the lighting is too low
   */
  const checkLightLevel = useCallback((ctx, width, height) => {
    try {
      // Sample center region
      const sampleSize = 100
      const x = Math.floor((width - sampleSize) / 2)
      const y = Math.floor((height - sampleSize) / 2)
      
      const imageData = ctx.getImageData(x, y, sampleSize, sampleSize)
      const data = imageData.data
      
      // Calculate average brightness
      let totalBrightness = 0
      for (let i = 0; i < data.length; i += 4) {
        const r = data[i]
        const g = data[i + 1]
        const b = data[i + 2]
        // Luminance formula
        totalBrightness += (0.299 * r + 0.587 * g + 0.114 * b)
      }
      
      const avgBrightness = totalBrightness / (data.length / 4)
      
      // Consider low light if average brightness is below 50
      setIsLowLight(avgBrightness < 50)
      
    } catch (e) {
      // Ignore errors in light detection
    }
  }, [])

  /**
   * Get video dimensions
   */
  const getVideoDimensions = useCallback(() => {
    if (!videoRef.current) return { width: 640, height: 480 }
    return {
      width: videoRef.current.videoWidth || 640,
      height: videoRef.current.videoHeight || 480
    }
  }, [])

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      stopCamera()
    }
  }, [stopCamera])

  return {
    videoRef,
    canvasRef,
    isStreaming,
    cameraReady,
    error,
    isLowLight,
    startCamera,
    stopCamera,
    captureFrame,
    getVideoDimensions
  }
}

export default useCamera
