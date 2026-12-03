import { useState, useEffect, useRef } from 'react'
import { llm } from '../services/llm'
import salmonCerrado from '../../assets/salmon_cerrado.png'
import salmonAbierto from '../../assets/salmon_abierto.png'

const PREGUNTAS_FRECUENTES = [
  {
    titulo: '¿Cómo funciona el turno 14x14?',
    respuesta: 'El régimen 14x14 consiste en 14 días continuos de trabajo en pontón o centro de cultivo, seguidos de 14 días de descanso compensatorio ininterrumpido. AquaChile cubre traslados marítimos, alimentación completa y habitabilidad en pontones climatizados.'
  },
  {
    titulo: '¿Qué certificaciones exigen para faena?',
    respuesta: 'Para labores marítimas y operativas se requiere Examen Médico Ocupacional vigente para grandes altitudes geográficas/marítimas, y según el cargo: Licencia D (Grúa Horquilla), Matrícula de Buceo o Certificación SEC (eléctricos).'
  },
  {
    titulo: '¿En qué consiste la evaluación psicológica?',
    respuesta: 'Es una entrevista técnica y por competencias focalizada en adaptabilidad al aislamiento geográfico, trabajo en equipo en pontón, comunicación asertiva y apego estricto a las normas de seguridad y bioseguridad de AquaChile.'
  },
  {
    titulo: '¿Cómo sabré si avanza mi postulación?',
    respuesta: 'Al completar el formulario web recibirás un correo de confirmación. Cada vez que tu postulación avance de etapa (Revisión, Citación a entrevista o Resultado final), te notificaremos automáticamente por correo electrónico.'
  }
]

export default function ChatWidget() {
  const [isOpen, setIsOpen] = useState(false)
  const [messages, setMessages] = useState([
    {
      sender: 'bot',
      text: '¡Hola! Soy Salmón Asistente de AquaChile. ¿En qué te puedo orientar hoy sobre el proceso de postulación?'
    }
  ])
  const [inputText, setInputText] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [isTalking, setIsTalking] = useState(false)
  const [mouthOpen, setMouthOpen] = useState(false)

  const messagesEndRef = useRef(null)

  // Auto-scroll hacia el final del chat
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages, isTalking, isLoading])

  // Animación de hablar (alternar entre boca abierta y cerrada)
  useEffect(() => {
    if (!isTalking) {
      setMouthOpen(false)
      return
    }
    const interval = setInterval(() => {
      setMouthOpen((prev) => !prev)
    }, 220)
    return () => clearInterval(interval)
  }, [isTalking])

  // Efecto máquina de escribir (Typewriter)
  const escribirRespuestaBot = (textoCompleto) => {
    setIsTalking(true)
    let index = 0
    // Añadimos el mensaje vacío del bot que se irá rellenando
    setMessages((prev) => [...prev, { sender: 'bot', text: '' }])

    const intervalId = setInterval(() => {
      index++
      const trozo = textoCompleto.slice(0, index)
      setMessages((prev) => {
        const actualizados = [...prev]
        actualizados[actualizados.length - 1] = { sender: 'bot', text: trozo }
        return actualizados
      })

      if (index >= textoCompleto.length) {
        clearInterval(intervalId)
        setIsTalking(false)
      }
    }, 18) // velocidad natural de tipeo
  }

  const isBusy = isTalking || isLoading

  const handleSelectFAQ = (faq) => {
    if (isBusy) return
    const userMsg = { sender: 'user', text: faq.titulo }
    setMessages((prev) => [...prev, userMsg])
    setTimeout(() => {
      escribirRespuestaBot(faq.respuesta)
    }, 250)
  }

  const handleSendMessage = async (e) => {
    e.preventDefault()
    if (!inputText.trim() || isBusy) return

    const userText = inputText.trim()
    const historialPrevio = messages.slice(-8)
    setInputText('')
    setMessages((prev) => [...prev, { sender: 'user', text: userText }])
    setIsLoading(true)

    try {
      const data = await llm.chatSalmon(userText, historialPrevio)
      setIsLoading(false)
      escribirRespuestaBot(data.respuesta)
    } catch {
      setIsLoading(false)
      setTimeout(() => {
        escribirRespuestaBot(
          `Gracias por tu consulta sobre "${userText}". En este momento el asistente IA está sin conexión, pero puedes pulsar una de las preguntas frecuentes o completar el formulario de postulación para que el equipo revise tu ficha.`
        )
      }, 250)
    }
  }

  const avatarActual = mouthOpen ? salmonAbierto : salmonCerrado

  return (
    <div className="chat-widget-container">
      {/* Ventana del Chat */}
      {isOpen && (
        <div className="chat-window">
          {/* Header */}
          <div className="chat-header">
            <div className="chat-header-info">
              <div className="salmon-avatar-header">
                <img src={avatarActual} alt="Salmón AquaChile" className="avatar-img" />
              </div>
              <div>
                <strong>Asistente Salmón</strong>
                <small>{isLoading ? 'Pensando…' : isTalking ? 'Hablando…' : 'En línea · Orientación AquaChile'}</small>
              </div>
            </div>
            <button className="chat-close-btn" onClick={() => setIsOpen(false)} aria-label="Cerrar chat">✕</button>
          </div>

          {/* Cuerpo de Mensajes */}
          <div className="chat-messages">
            {messages.map((m, idx) => (
              <div key={idx} className={`chat-message ${m.sender}`}>
                {m.sender === 'bot' && (
                  <img
                    src={idx === messages.length - 1 && isTalking ? avatarActual : salmonCerrado}
                    alt="Salmón"
                    className="msg-avatar"
                  />
                )}
                <div className="chat-bubble">
                  {m.text}
                  {m.sender === 'bot' && isTalking && idx === messages.length - 1 && (
                    <span className="typewriter-cursor">|</span>
                  )}
                </div>
              </div>
            ))}

            {/* Chips de Preguntas Frecuentes */}
            <div className="chat-faq-chips">
              <span className="chat-faq-label">Preguntas frecuentes:</span>
              {PREGUNTAS_FRECUENTES.map((faq, idx) => (
                <button
                  key={idx}
                  type="button"
                  className="chat-chip-btn"
                  disabled={isBusy}
                  onClick={() => handleSelectFAQ(faq)}
                >
                  {faq.titulo}
                </button>
              ))}
            </div>

            <div ref={messagesEndRef} />
          </div>

          {/* Formulario de Entrada */}
          <form onSubmit={handleSendMessage} className="chat-input-form">
            <input
              type="text"
              maxLength={500}
              placeholder={isLoading ? 'Consultando a Gemini…' : isTalking ? 'El asistente está respondiendo…' : 'Escribe tu consulta aquí...'}
              value={inputText}
              disabled={isBusy}
              onChange={(e) => setInputText(e.target.value)}
            />
            <button type="submit" className="chat-send-btn" disabled={!inputText.trim() || isBusy}>
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <line x1="22" y1="2" x2="11" y2="13"></line>
                <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
              </svg>
            </button>
          </form>
        </div>
      )}

      {/* Botón Circular Flotante con Icono del Salmón */}
      <button
        className={`chat-floating-btn ${isOpen ? 'active' : ''}`}
        onClick={() => setIsOpen(!isOpen)}
        aria-label="Abrir asistente de preguntas"
      >
        {isOpen ? (
          <span style={{ fontSize: '20px', fontWeight: 'bold' }}>✕</span>
        ) : (
          <img src={salmonCerrado} alt="Chatbot Salmón" className="floating-salmon-icon" />
        )}
      </button>
    </div>
  )
}
