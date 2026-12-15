"use strict";

(() => {
    const coloresPorEstado = {
        Pendiente: "#c94f53",
        "En Proceso": "#d99b33",
        Resuelto: "#2a8764"
    };

    function crearContenidoEmergente(incidencia) {
        const contenido = document.createElement("section");
        contenido.className = "map-popup";

        const titulo = document.createElement("h3");
        titulo.textContent = incidencia.titulo;
        contenido.append(titulo);

        const descripcion = document.createElement("p");
        descripcion.textContent = incidencia.descripcion;
        contenido.append(descripcion);

        const categoria = document.createElement("p");
        categoria.textContent = `Categoría: ${incidencia.categoria}`;
        contenido.append(categoria);

        const estado = document.createElement("p");
        estado.className = "map-popup-status";
        estado.textContent = `Estado: ${incidencia.estado}`;
        contenido.append(estado);

        const fecha = document.createElement("small");
        fecha.textContent = `Reportada: ${incidencia.fecha}`;
        contenido.append(fecha);
        return contenido;
    }

    function mostrarEstado(elemento, mensaje, esError = false) {
        if (!elemento) {
            return;
        }
        elemento.textContent = mensaje;
        elemento.classList.toggle("map-status-error", esError);
    }

    function iniciarMapa(elemento) {
        const estadoMapa = document.getElementById(elemento.dataset.statusTarget);
        if (!window.L) {
            mostrarEstado(estadoMapa, "No se pudo cargar Leaflet. Recarga la página para volver a intentar.", true);
            return;
        }

        const mapa = window.L.map(elemento, {
            scrollWheelZoom: false
        }).setView([20, 0], 2);

        window.L.tileLayer(elemento.dataset.tileUrl, {
            maxZoom: 19,
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors'
        }).addTo(mapa);

        window.setTimeout(() => mapa.invalidateSize(), 0);

        if (elemento.dataset.mode === "seleccionar") {
            iniciarSeleccion(elemento, mapa, estadoMapa);
            return;
        }

        iniciarMarcadores(elemento, mapa, estadoMapa);
    }

    function iniciarSeleccion(elemento, mapa, estadoMapa) {
        const latitud = document.getElementById(elemento.dataset.latitudeTarget);
        const longitud = document.getElementById(elemento.dataset.longitudeTarget);
        const marcadorInicial = latitud.value && longitud.value
            ? [Number(latitud.value), Number(longitud.value)]
            : null;
        let marcador = marcadorInicial
            ? window.L.marker(marcadorInicial).addTo(mapa)
            : null;

        function guardarCoordenadas(punto) {
            const lat = punto.lat.toFixed(6);
            const lon = punto.lng.toFixed(6);
            latitud.value = lat;
            longitud.value = lon;
            if (marcador) {
                marcador.setLatLng(punto);
            } else {
                marcador = window.L.marker(punto).addTo(mapa);
            }
            mostrarEstado(estadoMapa, `Ubicación seleccionada: ${lat}, ${lon}.`);
        }

        if (marcadorInicial) {
            mapa.setView(marcadorInicial, 15);
            mostrarEstado(
                estadoMapa,
                `Ubicación seleccionada: ${Number(marcadorInicial[0]).toFixed(6)}, ${Number(marcadorInicial[1]).toFixed(6)}.`
            );
        }

        mapa.on("click", (evento) => guardarCoordenadas(evento.latlng));

        const botonUbicacion = document.querySelector("[data-usar-ubicacion]");
        if (botonUbicacion) {
            botonUbicacion.addEventListener("click", () => {
                if (!navigator.geolocation) {
                    mostrarEstado(estadoMapa, "Este navegador no permite obtener la ubicación.", true);
                    return;
                }

                botonUbicacion.disabled = true;
                mostrarEstado(estadoMapa, "Solicitando permiso para obtener tu ubicación...");
                navigator.geolocation.getCurrentPosition(
                    (posicion) => {
                        const punto = window.L.latLng(
                            posicion.coords.latitude,
                            posicion.coords.longitude
                        );
                        mapa.flyTo(punto, 16);
                        guardarCoordenadas(punto);
                        botonUbicacion.disabled = false;
                    },
                    (error) => {
                        botonUbicacion.disabled = false;
                        const mensaje = error.code === error.PERMISSION_DENIED
                            ? "No se concedió permiso de ubicación. Puedes seleccionar el punto en el mapa."
                            : "No se pudo obtener la ubicación. Selecciona el punto directamente en el mapa.";
                        mostrarEstado(estadoMapa, mensaje, true);
                    },
                    { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 }
                );
            });
        }
    }

    function iniciarMarcadores(elemento, mapa, estadoMapa) {
        const marcadores = new Map();

        function agregarMarcador(incidencia) {
            const color = coloresPorEstado[incidencia.estado] || coloresPorEstado.Pendiente;
            const marcadorPrevio = marcadores.get(incidencia.id);
            if (marcadorPrevio) {
                mapa.removeLayer(marcadorPrevio);
            }

            const marcador = window.L.circleMarker(
                [incidencia.latitud, incidencia.longitud],
                {
                    radius: 8,
                    color,
                    fillColor: color,
                    fillOpacity: 0.88,
                    weight: 2
                }
            ).bindPopup(crearContenidoEmergente(incidencia));
            marcador.addTo(mapa);
            marcadores.set(incidencia.id, marcador);
            return marcador;
        }

        async function cargarIncidencias() {
            mostrarEstado(estadoMapa, "Cargando reportes guardados...");
            try {
                const respuesta = await fetch(elemento.dataset.apiUrl, {
                    headers: { Accept: "application/json" },
                    credentials: "same-origin"
                });
                if (!respuesta.ok) {
                    throw new Error(`El servidor respondió ${respuesta.status}.`);
                }

                const incidencias = await respuesta.json();
                if (!Array.isArray(incidencias)) {
                    throw new Error("La respuesta de reportes no tiene el formato esperado.");
                }

                for (const incidencia of incidencias) {
                    agregarMarcador(incidencia);
                }

                if (incidencias.length) {
                    const limites = window.L.featureGroup(Array.from(marcadores.values()));
                    mapa.fitBounds(limites.getBounds().pad(0.15), { maxZoom: 15 });
                    mostrarEstado(
                        estadoMapa,
                        `${incidencias.length} ${incidencias.length === 1 ? "reporte encontrado" : "reportes encontrados"}.`
                    );
                } else {
                    mostrarEstado(estadoMapa, "Todavía no hay incidencias registradas para mostrar.");
                }
            } catch (error) {
                mostrarEstado(estadoMapa, "No fue posible cargar los reportes. Intenta recargar la página.", true);
                console.error("Error al cargar las incidencias del mapa:", error);
            }
        }

        elemento.addEventListener("incidencia:actualizada", (evento) => {
            const incidencia = evento.detail;
            if (!incidencia || !Number.isInteger(incidencia.id)) {
                return;
            }
            agregarMarcador(incidencia);
            mostrarEstado(estadoMapa, `El marcador de «${incidencia.titulo}» se actualizó.`);
        });

        cargarIncidencias();
    }

    document.addEventListener("DOMContentLoaded", () => {
        document.querySelectorAll("[data-mapa-incidencias]").forEach(iniciarMapa);
    });

    window.BarrioActivoMapa = Object.freeze({
        actualizarIncidencia(incidencia) {
            document
                .querySelectorAll('[data-mapa-incidencias][data-mode="reportes"]')
                .forEach((elemento) => {
                    elemento.dispatchEvent(
                        new CustomEvent("incidencia:actualizada", { detail: incidencia })
                    );
                });
        }
    });
})();
