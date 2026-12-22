// Przed pierwszym malowaniem, żeby ciemny motyw nie błysnął bielą.
const savedTheme = localStorage.getItem("wiki-theme");
if (savedTheme) document.documentElement.dataset.theme = savedTheme;
