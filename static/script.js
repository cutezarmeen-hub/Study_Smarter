document.addEventListener("DOMContentLoaded", () => {

    const button = document.getElementById("menuButton");
    const sidebar = document.getElementById("sidebar");

    if (button && sidebar) {

        button.addEventListener("click", () => {
            sidebar.classList.toggle("open");
        });

        document.addEventListener("click", (event) => {

            if (
                window.innerWidth <= 680 &&
                sidebar.classList.contains("open") &&
                !sidebar.contains(event.target) &&
                !button.contains(event.target)
            ) {
                sidebar.classList.remove("open");
            }

        });
    }

});