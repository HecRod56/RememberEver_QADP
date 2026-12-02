# Remember Ever 🎬📺

Aplicación web desarrollada en Django para gestionar watchlists de películas y series, monitorear fechas de expiración de licencias en streaming y recomendar suscripciones óptimas.

## 🛠️ Requisitos previos
* Python 3.11+
* Git

## 🚀 Instalación y ejecución local

1. **Clonar el repositorio y entrar a la rama estable:**
   \`\`\`bash
   git clone <URL_DEL_REPO>
   cd remember-ever
   git checkout main
   \`\`\`

2. **Crear y activar entorno virtual:**
   \`\`\`bash
   python -m venv venv
   # En Windows:
   venv\Scripts\activate
   # En Linux/Mac:
   source venv/bin/activate
   \`\`\`

3. **Instalar dependencias:**
   \`\`\`bash
   pip install -r requirements.txt
   \`\`\`

4. **Configurar variables de entorno:**
   Crea un archivo `.env` en la raíz basado en `.env.example` y agrega tus llaves:
   \`\`\`env
   SECRET_KEY=tu_clave_secreta_django
   DEBUG=True
   TMDB_API_KEY=tu_api_key_de_tmdb
   MOTN_API_KEY=tu_api_key_de_movie_of_the_night
   \`\`\`

5. **Aplicar migraciones y levantar servidor:**
   \`\`\`bash
   python manage.py migrate
   python manage.py createsuperuser  # Opcional, para entrar al admin
   python manage.py runserver
   \`\`\`

## 🧪 Ejecución de Pruebas (Quality Assurance)
Para correr la suite de pruebas unitarias y verificar la cobertura de código:
\`\`\`bash
pytest
# O con reporte de cobertura:
coverage run -m pytest
coverage report -m
\`\`\`

## 🏗️ Arquitectura y Patrones (Para la presentación)
* **Apps de Django:** `users`, `catalog`, `subscriptions`, `core`.
* **Integraciones externas:** TMDB API (metadatos y catálogos) y Movie of the Night API (disponibilidad y expiración en plataformas).
* **Patrones de Diseño (GoF):**
  * **Strategy:** Cálculo de recomendaciones de suscripción según el catálogo pendiente del usuario.
  * **Factory:** Creación e instanciación unificada de objetos de medios (películas/series) desde las respuestas de las APIs.
  * **Observer:** Notificación/actualización de estado ante cambios en watchlists o vencimientos próximos.