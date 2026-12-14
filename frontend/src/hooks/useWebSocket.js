import { useState, useRef, useCallback, useEffect } from 'react'

/**
 * WebSocket connection status
 */
export const ConnectionStatus = {
  DISCONNECTED: 'disconnected',
  CONNECTING: 'connecting',
  CONNECTED: 'connected',
  ERROR: 'error'
}

/**
 * Custom hook for WebSocket connection to the detection backend
 */
export function useWebSocket(url = null) {
  const wsRef = useRef(null)
  const reconnectTimeoutRef = useRef(null)
  const reconnectAttempts = useRef(0)
  
  const [status, setStatus] = useState(ConnectionStatus.DISCONNECTED)
  const [lastMessage, setLastMessage] = useState(null)
  const [error, setError] = useState(null)
  const [clientId, setClientId] = useState(null)
  
  // Configuration
  const maxReconnectAttempts = 5
  const baseReconnectDelay = 2000

  // Determine WebSocket URL
  const getWebSocketUrl = useCallback(() => {
    if (url) return url
    
    // Default to backend URL
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const host = window.location.hostname
    const port = 8000 // Backend port
    
    return `${protocol}//${host}:${port}/ws/detect`
  }, [url])

  /**
   * Connect to WebSocket server
   */
  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      console.log('WebSocket already connected')
      return
    }
    
    // Clear any existing connection
    if (wsRef.current) {
      wsRef.current.close()
    }
    
    setStatus(ConnectionStatus.CONNECTING)
    setError(null)
    
    try {
      const wsUrl = getWebSocketUrl()
      console.log(`Connecting to WebSocket: ${wsUrl}`)
      
      wsRef.current = new WebSocket(wsUrl)
      
      wsRef.current.onopen = () => {
        console.log('WebSocket connected')
        setStatus(ConnectionStatus.CONNECTED)
        reconnectAttempts.current = 0
      }
      
      wsRef.current.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data)
          
          // Handle different message types
          if (data.type === 'connected') {
            setClientId(data.client_id)
            console.log(`Assigned client ID: ${data.client_id}`)
          } else if (data.type === 'error') {
            setError(data.message)
          } else if (data.type === 'detection') {
            setLastMessage(data)
          } else if (data.type === 'config_updated') {
            console.log('Config updated:', data)
          }
          
        } catch (e) {
          console.error('Failed to parse WebSocket message:', e)
        }
      }
      
      wsRef.current.onerror = (event) => {
        console.error('WebSocket error:', event)
        setStatus(ConnectionStatus.ERROR)
        setError('Connection error')
      }
      
      wsRef.current.onclose = (event) => {
        console.log(`WebSocket closed: ${event.code} ${event.reason}`)
        setStatus(ConnectionStatus.DISCONNECTED)
        
        // Attempt reconnect if not intentionally closed
        if (event.code !== 1000 && reconnectAttempts.current < maxReconnectAttempts) {
          attemptReconnect()
        }
      }
      
    } catch (err) {
      console.error('Failed to create WebSocket:', err)
      setStatus(ConnectionStatus.ERROR)
      setError(err.message)
    }
  }, [getWebSocketUrl])

  /**
   * Disconnect from WebSocket server
   */
  const disconnect = useCallback(() => {
    // Clear reconnect timer
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current)
      reconnectTimeoutRef.current = null
    }
    
    // Reset reconnect attempts to prevent auto-reconnect
    reconnectAttempts.current = maxReconnectAttempts
    
    if (wsRef.current) {
      wsRef.current.close(1000, 'Client disconnect')
      wsRef.current = null
    }
    
    setStatus(ConnectionStatus.DISCONNECTED)
    setClientId(null)
  }, [])

  /**
   * Attempt to reconnect with exponential backoff
   */
  const attemptReconnect = useCallback(() => {
    reconnectAttempts.current += 1
    const delay = baseReconnectDelay * Math.pow(2, reconnectAttempts.current - 1)
    
    console.log(`Reconnecting in ${delay}ms (attempt ${reconnectAttempts.current}/${maxReconnectAttempts})`)
    
    reconnectTimeoutRef.current = setTimeout(() => {
      connect()
    }, delay)
  }, [connect])

  /**
   * Send binary frame data
   */
  const sendFrame = useCallback((blob) => {
    if (wsRef.current?.readyState !== WebSocket.OPEN) {
      return false
    }
    
    wsRef.current.send(blob)
    return true
  }, [])

  /**
   * Send JSON message
   */
  const sendMessage = useCallback((data) => {
    if (wsRef.current?.readyState !== WebSocket.OPEN) {
      return false
    }
    
    wsRef.current.send(JSON.stringify(data))
    return true
  }, [])

  /**
   * Update configuration (language, sample rate)
   */
  const updateConfig = useCallback((config) => {
    return sendMessage({
      type: 'config',
      ...config
    })
  }, [sendMessage])

  /**
   * Send ping to keep connection alive
   */
  const ping = useCallback(() => {
    return sendMessage({ type: 'ping' })
  }, [sendMessage])

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      disconnect()
    }
  }, [disconnect])

  return {
    status,
    isConnected: status === ConnectionStatus.CONNECTED,
    isConnecting: status === ConnectionStatus.CONNECTING,
    lastMessage,
    error,
    clientId,
    connect,
    disconnect,
    sendFrame,
    sendMessage,
    updateConfig,
    ping
  }
}

export default useWebSocket
