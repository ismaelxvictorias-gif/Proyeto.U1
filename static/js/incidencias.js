"use strict";

(() => {
    function claseEstado(estado) {
        if (estado === "Pendiente") {
            return "status-pendiente";
        }
        if (estado === "En Proceso") {
            return "status-proceso";
        }
        return "status-resuelto";
    }

    async function guardarEstado(formulario) {
        const boton = formulario.querySelector('button[type="submit"]');
        const token = formulario.querySelector('input[name="csrf_token"]')?.value || "";
        const resultado = document.getElementById("estado-actualizacion");
        const fila = formulario.closest("[data-incidencia-row]");
        boton.disabled = true;
        resultado.classList.remove("update-feedback-error");
        resultado.classList.remove("update-feedback-warning");
        resultado.textContent = "Guardando cambio de estado...";

        try {
            const respuesta = await fetch(formulario.action, {
                method: "POST",
                body: new FormData(formulario),
                headers: {
                    Accept: "application/json",
                    "X-CSRFToken": token
                },
                credentials: "same-origin"
            });
            const cuerpo = await respuesta.text();
            let datos;
            try {
                datos = JSON.parse(cuerpo);
            } catch {
                datos = {};
            }

            if (!respuesta.ok) {
                throw new Error(
                    datos.error || `No se guardó el cambio (HTTP ${respuesta.status}).`
                );
            }
            if (!datos || !Number.isInteger(datos.id) || !datos.estado) {
                throw new Error("El servidor devolvió una respuesta de estado inválida.");
            }

            const etiqueta = fila.querySelector("[data-estado-visible]");
            etiqueta.textContent = datos.estado;
            etiqueta.className = `status-badge ${claseEstado(datos.estado)}`;
            if (datos.aviso_notificacion) {
                resultado.classList.add("update-feedback-warning");
                resultado.textContent = `Estado actualizado: ${datos.titulo} — ${datos.estado}. ${datos.aviso_notificacion}`;
            } else {
                resultado.textContent = `Estado actualizado: ${datos.titulo} — ${datos.estado}.`;
            }

            if (window.BarrioActivoMapa) {
                window.BarrioActivoMapa.actualizarIncidencia(datos);
            }
        } catch (error) {
            resultado.classList.remove("update-feedback-warning");
            resultado.textContent = error.message || "No fue posible guardar el estado.";
            resultado.classList.add("update-feedback-error");
        } finally {
            boton.disabled = false;
        }
    }

    document.addEventListener("submit", (evento) => {
        const formularioEstado = evento.target.closest("[data-estado-form]");
        if (formularioEstado) {
            evento.preventDefault();
            guardarEstado(formularioEstado);
            return;
        }

        const formularioEliminar = evento.target.closest("[data-confirmar-eliminacion]");
        if (formularioEliminar && !window.confirm("¿Eliminar esta incidencia y su historial? Esta acción no se puede deshacer.")) {
            evento.preventDefault();
        }
    });
})();
