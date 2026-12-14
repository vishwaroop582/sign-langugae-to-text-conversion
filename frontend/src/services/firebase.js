import { useState, useCallback, useEffect } from 'react'
import { initializeApp } from 'firebase/app'
import { 
  getAuth, 
  signInAnonymously, 
  onAuthStateChanged 
} from 'firebase/auth'
import {
  getFirestore,
  collection,
  addDoc,
  query,
  where,
  orderBy,
  limit,
  getDocs,
  deleteDoc,
  doc,
  serverTimestamp
} from 'firebase/firestore'
import { connectAuthEmulator } from 'firebase/auth'
import { connectFirestoreEmulator } from 'firebase/firestore'

// Firebase configuration - replace with your config
const firebaseConfig = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY || '',
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN || '',
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID || '',
  storageBucket: import.meta.env.VITE_FIREBASE_STORAGE_BUCKET || '',
  messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID || '',
  appId: import.meta.env.VITE_FIREBASE_APP_ID || ''
}

// Check if Firebase is configured
const isFirebaseConfigured = Boolean(firebaseConfig.apiKey && firebaseConfig.projectId)

// Initialize Firebase (only if configured)
let app = null
let auth = null
let db = null

if (isFirebaseConfigured) {
  try {
    app = initializeApp(firebaseConfig)
    auth = getAuth(app)
    db = getFirestore(app)

    if (import.meta.env.VITE_USE_FIREBASE_EMULATORS === 'true') {
      connectAuthEmulator(auth, 'http://127.0.0.1:9099', { disableWarnings: true })
      connectFirestoreEmulator(db, '127.0.0.1', 8080)
    }
  } catch (error) {
    console.warn('Firebase initialization failed:', error)
  }
}

/**
 * Custom hook for Firebase authentication and data storage
 */
export function useFirebase() {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [history, setHistory] = useState([])

  // Check if Firebase is available
  const isAvailable = isFirebaseConfigured && app !== null

  /**
   * Sign in anonymously
   */
  const signIn = useCallback(async () => {
    if (!isAvailable || !auth) {
      // Create mock user for local development
      const mockUser = {
        uid: `local_${Date.now()}`,
        isAnonymous: true,
        isMock: true
      }
      setUser(mockUser)
      setLoading(false)
      return mockUser
    }

    try {
      setLoading(true)
      setError(null)
      const result = await signInAnonymously(auth)
      return result.user
    } catch (err) {
      setError(err.message)
      console.error('Sign in error:', err)
      return null
    } finally {
      setLoading(false)
    }
  }, [isAvailable])

  /**
   * Sign out
   */
  const signOut = useCallback(async () => {
    if (!isAvailable || !auth) {
      setUser(null)
      return
    }

    try {
      await auth.signOut()
      setUser(null)
      setHistory([])
    } catch (err) {
      setError(err.message)
    }
  }, [isAvailable])

  /**
   * Save a detection to history
   */
  const saveDetection = useCallback(async (detection) => {
    if (!user) return null

    const detectionData = {
      userId: user.uid,
      gesture: detection.gesture,
      confidence: detection.confidence,
      language: detection.language || 'ASL',
      timestamp: new Date().toISOString(),
      isMock: user.isMock || false
    }

    // For mock users, just update local state
    if (user.isMock || !isAvailable || !db) {
      const mockId = `local_${Date.now()}`
      setHistory(prev => [{ id: mockId, ...detectionData }, ...prev].slice(0, 100))
      return mockId
    }

    try {
      const docRef = await addDoc(collection(db, 'detections'), {
        ...detectionData,
        timestamp: serverTimestamp()
      })
      
      // Update local history
      setHistory(prev => [{ id: docRef.id, ...detectionData }, ...prev].slice(0, 100))
      
      return docRef.id
    } catch (err) {
      console.error('Failed to save detection:', err)
      return null
    }
  }, [user, isAvailable])

  /**
   * Load detection history
   */
  const loadHistory = useCallback(async (maxItems = 50) => {
    if (!user) return []

    // For mock users, return current local history
    if (user.isMock || !isAvailable || !db) {
      return history
    }

    try {
      const q = query(
        collection(db, 'detections'),
        where('userId', '==', user.uid),
        orderBy('timestamp', 'desc'),
        limit(maxItems)
      )

      const snapshot = await getDocs(q)
      const items = snapshot.docs.map(doc => ({
        id: doc.id,
        ...doc.data(),
        timestamp: doc.data().timestamp?.toDate?.()?.toISOString() || doc.data().timestamp
      }))

      setHistory(items)
      return items
    } catch (err) {
      console.error('Failed to load history:', err)
      return []
    }
  }, [user, isAvailable, history])

  /**
   * Clear all history
   */
  const clearHistory = useCallback(async () => {
    if (!user) return false

    // For mock users, just clear local state
    if (user.isMock || !isAvailable || !db) {
      setHistory([])
      return true
    }

    try {
      const q = query(
        collection(db, 'detections'),
        where('userId', '==', user.uid)
      )

      const snapshot = await getDocs(q)
      
      // Delete all documents
      const deletePromises = snapshot.docs.map(docSnapshot => 
        deleteDoc(doc(db, 'detections', docSnapshot.id))
      )
      
      await Promise.all(deletePromises)
      setHistory([])
      return true
    } catch (err) {
      console.error('Failed to clear history:', err)
      return false
    }
  }, [user, isAvailable])

  // Listen for auth state changes
  useEffect(() => {
    if (!isAvailable || !auth) {
      setLoading(false)
      return
    }

    const unsubscribe = onAuthStateChanged(auth, (firebaseUser) => {
      setUser(firebaseUser)
      setLoading(false)
    })

    return () => unsubscribe()
  }, [isAvailable])

  return {
    user,
    loading,
    error,
    history,
    isAvailable,
    signIn,
    signOut,
    saveDetection,
    loadHistory,
    clearHistory
  }
}

export default useFirebase
