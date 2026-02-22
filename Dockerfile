# Utiliser une image Python de base (slim est plus légère)
FROM python:3.11-slim

# Définir le répertoire de travail dans le conteneur
WORKDIR /app

# Copier le fichier des dépendances
# Vous DEVEZ avoir un fichier 'requirements.txt' dans le même dossier
COPY requirements.txt ./

# Installer les dépendances
RUN pip install --no-cache-dir -r requirements.txt

# Copier tout le code de votre application (app.py, etc.)
COPY . .

# Exposer le port par défaut de Streamlit
EXPOSE 8501

# Commande pour lancer l'application Streamlit
# Assurez-vous que votre fichier principal s'appelle 'app.py'
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]