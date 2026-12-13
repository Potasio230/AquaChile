export default function DataPrivacyNotice({ className = '' }) {
  return (
    <aside
      className={`data-privacy-notice${className ? ` ${className}` : ''}`}
      aria-label="Aviso de protección de datos"
    >
      <strong>Uso de datos personales.</strong> Los datos y el currículum que entregues serán tratados por
      AquaChile únicamente para gestionar este proceso de selección, conforme a la Ley N° 21.719 de
      Protección de Datos Personales. Puedes ejercer tus derechos de acceso, rectificación, supresión y
      oposición contactando al equipo de Personas. No envíes datos sensibles que no sean necesarios.
    </aside>
  )
}
