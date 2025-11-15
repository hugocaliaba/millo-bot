// frontend/serve.js

const express = require('express');
const path = require('path');
const app = express();

const PORT = 3000;

// CORRECTO: Le decimos a Express que la carpeta 'public' contiene
// todos los archivos estáticos (HTML, CSS, JS, imágenes).
app.use(express.static(path.join(__dirname, 'public')));

// NOTA: Ya NO necesitamos la sección app.get('/') porque
// express.static se encarga de buscar 'index.html' automáticamente
// cuando alguien visita la ruta raíz ('/').

// Ponemos el servidor a escuchar en el puerto 3000
app.listen(PORT, () => {
console.log(`--> Interfaz de usuario lista en http://localhost:${PORT} <--`);
console.log('Abre esa dirección en tu navegador.');
});