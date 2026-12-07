<div align="center">
  <img style="width: 30%;" src="Logo.png" alt="GameScope project image">

  # **GameScope**

  ## **DESCRIPTION**
  GameScope is a Django game discovery and review website. It searches CheapShark and Steam, uses RAWG as an optional fallback, stores matching games in a local database, and lets community members submit ratings and request editorial reviews.

COLOR PALETTE            |  DEMO
:-------------------------:|:-------------------------:
<img style="width: 100%;" src="Colorpalette.png" alt="Color Palette">  |  <img style="width: 100%;" src="example-here-is-a-sample.gif" alt="GameScope demo">
</div>

## **KEY FEATURES**

- Search for games with CheapShark and Steam, plus optional RAWG API fallback.
- View game details, current prices, screenshots, descriptions, and external links.
- Sign up and sign in to submit and update a community rating for any game.
- Submit a unique review request for a game.
- Allow superusers to create official editorial reviews and manage custom game entries.
- Cache API search results and game details to reduce repeated external requests.
- Use a responsive dark interface with lime, purple, and charcoal colors.

## **HOW TO USE (Visual Studio Code)**

1. Open the project folder in Visual Studio Code.
2. Open a terminal with **Terminal → New Terminal**.
3. Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

4. Install the dependencies:

```bash
python -m pip install -r requirements.txt
```

5. Apply the database migrations:

```bash
python manage.py migrate
```

6. Start the development server:

```bash
python manage.py runserver
```

7. Visit [http://127.0.0.1:8000](http://127.0.0.1:8000). Stop the server with **Control-C**.

### Optional RAWG setup

Create a RAWG API key and set `RAWG_API_KEY` in the server environment before starting Django:

```bash
export RAWG_API_KEY="your_api_key"
```

### Administrator setup

Create a superuser account to publish and manage official reviews:

```bash
python manage.py createsuperuser
```

### Deployment settings

Before deploying, set a private `DJANGO_SECRET_KEY`, set `DEBUG=False`, and configure `DJANGO_ALLOWED_HOSTS` for the deployed domain. Do not commit real API keys or secret keys.

## **PROJECT STRUCTURE**

- `app/` — models, forms, views, and Django templates
- `config/` — project settings and URL routing
- `static/css/` — responsive site styling
- `static/js/` — search suggestions and rating display behavior
- `manage.py` — Django management commands
- `requirements.txt` — Python dependencies

The local database is `db.sqlite3`. Run `python manage.py migrate` after changing models.

## **LICENSE**

No license has been specified for this project.
