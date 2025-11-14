const express = require('express');
const path = require('path');
const app = express();
const PORT = 3000; // El puerto donde se ejecutará tu página web

// La única función de este servidor es mostrar nuestro archivo index.html
app.get('/', (req, res) => {
res.sendFile(path.join(__dirname, 'index.html'));
});

// Ponemos el servidor a escuchar en el puerto 3000
app.listen(PORT, () => {
console.log(`--> Interfaz de usuario lista en http://localhost:${PORT} <--`);
console.log('Abre esa dirección en tu navegador.');
});