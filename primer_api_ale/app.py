import json
from pathlib import Path

from flask import Flask, jsonify, render_template_string

# Creación de la aplicación Flask
app = Flask(__name__)


def _cargar_clientes():
    ruta_datos = Path(__file__).resolve().parent / "data" / "datos_clientes.json"
    with ruta_datos.open(encoding="utf-8") as archivo:
        return json.load(archivo)


# Endpoint 1: ruta principal
@app.route('/', methods=['GET'])
def home():
    return render_template_string("""
        <!doctype html>
        <html lang="es">
        <head>
            <meta charset="utf-8">
            <title>API REST de clientes</title>
        </head>
        <body>
            <h1>Índice de endpoints</h1>
            <table>
                <thead>
                    <tr>
                        <th>Método</th>
                        <th>Descripción</th>
                        <th>Ruta</th>
                        <th>Ejemplo de uso</th>
                    </tr>
                </thead>
                <tbody>
                    <tr>
                        <td>GET</td>
                        <td>Muestra este índice de endpoints.</td>
                        <td>/</td>
                        <td><a href="{{ url_for('home') }}">GET /</a></td>
                    </tr>
                    <tr>
                        <td>GET</td>
                        <td>Devuelve todos los clientes.</td>
                        <td>/clientes</td>
                        <td><a href="{{ url_for('obtener_clientes') }}">GET /clientes</a></td>
                    </tr>
                    <tr>
                        <td>GET</td>
                        <td>Devuelve el cliente cuyo ID coincide.</td>
                        <td>/clientes/&lt;id_cliente&gt;</td>
                        <td>
                            <a href="{{ url_for('obtener_cliente_id', id_cliente='CLI-2026-894021') }}">
                                GET /clientes/CLI-2026-894021
                            </a>
                        </td>
                    </tr>
                </tbody>
            </table>
        </body>
        </html>
    """)

# Definición de la ruta (/clientes) con un método GET
@app.route('/clientes', methods=['GET'])
def obtener_clientes():
    return jsonify(_cargar_clientes())


@app.route('/clientes/<id_cliente>', methods=['GET'])
def obtener_cliente_id(id_cliente):
    cliente = next(
        (cliente for cliente in _cargar_clientes() if cliente["id_cliente"] == id_cliente),
        None
    )
    if cliente is None:
        return jsonify({"error": "Cliente no encontrado"}), 404

    return jsonify(cliente)


if __name__ == '__main__':
    app.run(debug=True, port=5000)