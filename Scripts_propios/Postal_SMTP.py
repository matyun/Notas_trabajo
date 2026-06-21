smtp_host = "notification-dev.haulmer.net"
smtp_port = 25
smtp_user = "test-paul/test-techblower" #username
smtp_pass = "MrTqBdzaCGa2QfCqkswdaKUP" #smtp pass

remitente = "prueba-correo-matias@techblower.lat"
destinatario = "matias.casillatest@gmail.com"
asunto = "Correo de prueba sac, cosigo python test"
tag = "Hosting-suspension-de-cuenta" #tag acorde al mensaje coordinado con Hosting (Matias Aros) para llevar control

html_body = """<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Correo de Prueba</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            background-color: #f4f4f4;
            margin: 0;
            padding: 0;
        }
        .email-container {
            max-width: 600px;
            margin: 0 auto;
            background-color: #ffffff;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 4px 8px rgba(0, 0, 0, 0.1);
        }
        .header {
            text-align: center;
            padding-bottom: 20px;
            border-bottom: 1px solid #dddddd;
        }
        .header h1 {
            font-size: 24px;
            color: #333333;
        }
        .content {
            padding: 20px 0;
            text-align: center;
        }
        .content p {
            font-size: 16px;
            color: #555555;
            line-height: 1.6;
        }
        .content a {
            color: #007BFF;
            text-decoration: none;
        }
        .content a:hover {
            text-decoration: underline;
        }
        .footer {
            text-align: center;
            padding-top: 20px;
            border-top: 1px solid #dddddd;
            font-size: 14px;
            color: #777777;
        }
    </style>
</head>
<body>
    <div class="email-container">
        <!-- Encabezado -->
        <div class="header">
            <h1>Correo de Prueba</h1>
        </div>

        <!-- Contenido -->
        <div class="content">
            <p>
                Este es un correo de prueba enviado con la herramienta postal. 
                Visita mi <a href="https://test3.andromeda-deploy.site/">Cartelera de peliculas</a>.
            </p>
        </div>

        <!-- Pie de página -->
        <div class="footer">
            <p>Este es un correo automático, por favor no responder.</p>
        </div>
    </div>
</body>
</html>
"""

def enviar_correo_postal_smtp(
    smtp_host,
    smtp_port,
    smtp_user,
    smtp_pass,
    remitente,
    destinatario,
    asunto,
    html_body,
    tag
):
    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText

    msg = MIMEMultipart("alternative")
    msg["From"] = remitente
    msg["To"] = destinatario
    msg["Subject"] = asunto

    if tag:
        msg["X-Postal-Tag"] = tag

    msg.attach(MIMEText(html_body, "html", "utf-8"))

    try:
        if smtp_port == 465:
            server = smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=30)
        else:
            server = smtplib.SMTP(smtp_host, smtp_port, timeout=30)
            server.starttls()

        server.login(smtp_user, smtp_pass)
        server.sendmail(remitente, [destinatario], msg.as_string())
        server.quit()
        print("Correo SMTP enviado OK")

    except Exception as e:
        print("Error SMTP:", e)

enviar_correo_postal_smtp(
    smtp_host,
    smtp_port,
    smtp_user,
    smtp_pass,
    remitente,
    destinatario,
    asunto,
    html_body,
    tag
)


