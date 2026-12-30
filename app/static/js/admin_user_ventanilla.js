(() => {
    const area = document.getElementById("area");
    const role = document.getElementById("role");
    const grupo = document.getElementById("grupo-ventanilla");
    const select = document.getElementById("id_ventanilla");

    function actualizar() {
        grupo.hidden = role.value !== "ventanilla";

        for (const option of select.options) {
            if (!option.value) continue;
            const visible = option.dataset.area === area.value;
            option.hidden = !visible;
            option.disabled = !visible;
            if (!visible && option.selected) select.value = "";
        }
    }

    area.addEventListener("change", actualizar);
    role.addEventListener("change", actualizar);
    actualizar();
})();
