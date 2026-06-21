import requests

def enviar_correo_postal(api_url, api_key, remitente, destinatario, asunto, cuerpo):
    headers = {
        "X-Server-API-Key": api_key,
        "Content-Type": "application/json"
    }
    data = {
        "from": remitente,
        "to": destinatario,
        "subject": asunto,
        "tag": tag,
        #"plain_body": cuerpo,
        "html_body": cuerpo  # Opcional: versión HTML del correo
    }

    response = requests.post(api_url, headers=headers, json=data)

    if response.status_code == 200:
        print("Correo enviado con éxito.")
        print(response.json())  # Muestra la respuesta de la API
    else:
        print(f"Error al enviar el correo: {response.status_code}")
        print(response.text)

# Datos de configuración
api_url = "https://notification-dev.haulmer.net/api/v1/send/message"  # Cambia por la URL de tu servidor Postal
api_key = "4eR19ksfIV3uECvmp5zBcGJf"
remitente = "prueba-correo-matias@techblower.lat"
destinatario = "matias.casillatest@gmail.com"
asunto = "Correo de prueba sac, herramienta postal"
#cuerpo = "Correo de prueba con herramienta postal. Visita mi sitio https://test3.andromeda-deploy.site/ "
tag = "hosting-test-de-pruebas-de-largo-postal-tag-cosast"
cuerpo = """<!DOCTYPE html>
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


# Enviar correo
enviar_correo_postal(api_url, api_key, remitente, destinatario, asunto, cuerpo)

