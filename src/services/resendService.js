import { Resend } from "resend";
import { template } from "../../templates";

export async function enviarPostulacion() {
  if (!process.env.RESEND_API_KEY) {
    return { error: { message: "Configura Resend para enviar el correo de prueba." } };
  }
  const resend = new Resend(process.env.RESEND_API_KEY);
  const correoPrueba = process.env.CORREO_PRUEBA;
  if (!correoPrueba) {
    return { error: { message: "aquachileduoc@gmail.com" } };
  }

  const { data, error } = await resend.emails.send({
    from: "AquaChile <onboarding@resend.dev>",
    to: [correoPrueba],
    subject: "Confirmación de postulación - AquaChile",
    html: template,
  });

  if (error) return { error };
  return { data };
}
