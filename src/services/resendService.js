export async function enviarPostulacion() {
  try {
    const response = await fetch("/api/correo-prueba", { method: "POST" })
    const data = await response.json()

    if (!response.ok || data.estado !== "enviado") {
      const detalle = data.detalle || data.detail || "No se pudo enviar el correo de prueba"
      return { error: { message: detalle } }
    }
    return { data }
  } catch (error) {
    return { error: { message: error.message } }
  }
}
