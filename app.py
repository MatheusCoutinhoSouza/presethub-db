"""Ponto de entrada: python app.py  (ou: flask --app app run)"""
from presethub import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
