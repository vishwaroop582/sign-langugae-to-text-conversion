/**
 * API service for REST endpoints
 */

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'

/**
 * Check API health
 */
export async function checkHealth() {
  try {
    const response = await fetch(`${API_BASE}/health`)
    if (!response.ok) throw new Error('API not healthy')
    return await response.json()
  } catch (error) {
    console.error('Health check failed:', error)
    return null
  }
}

/**
 * Get supported languages and gestures
 */
export async function getLanguages() {
  try {
    const response = await fetch(`${API_BASE}/languages`)
    if (!response.ok) throw new Error('Failed to get languages')
    return await response.json()
  } catch (error) {
    console.error('Failed to get languages:', error)
    return {
      languages: ['ASL', 'BSL'],
      default: 'ASL',
      gestures: {
        ASL: {
          alphabet: 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split(''),
          words: ['Hello', 'Thank You', 'Yes', 'No', 'Please'],
          numbers: ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9']
        },
        BSL: {
          alphabet: 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split(''),
          words: ['Hello', 'Thank You', 'Yes', 'No', 'Please'],
          numbers: ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9']
        }
      }
    }
  }
}

/**
 * Detect sign from single image (REST endpoint)
 */
export async function detectSign(imageBase64, language = 'ASL') {
  try {
    const response = await fetch(`${API_BASE}/detect-sign`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        image: imageBase64,
        language
      })
    })
    
    if (!response.ok) {
      throw new Error(`Detection failed: ${response.statusText}`)
    }
    
    return await response.json()
  } catch (error) {
    console.error('Detection failed:', error)
    return null
  }
}

/**
 * Get WebSocket URL for real-time detection
 */
export function getWebSocketUrl() {
  const wsBase = import.meta.env.VITE_WS_URL
  if (wsBase) return wsBase
  
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const host = window.location.hostname
  const port = 8000
  
  return `${protocol}//${host}:${port}/ws/detect`
}

export default {
  checkHealth,
  getLanguages,
  detectSign,
  getWebSocketUrl
}
