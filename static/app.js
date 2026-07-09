/* Shared front-end behaviour for the whole app.
   Every handler is guarded, so this file is safe to load on any page. */
document.addEventListener('DOMContentLoaded', () => {

    /* --- Generic live search: filters rows of a .data-table by any cell/input value --- */
    const search = document.getElementById('searchInput');
    if (search) {
        const rows = document.querySelectorAll('.data-table tbody tr');
        search.addEventListener('input', () => {
            const f = search.value.toLowerCase();
            rows.forEach(row => {
                const inputs = [...row.querySelectorAll('input')].map(i => i.value).join(' ');
                const text = (row.textContent + ' ' + inputs).toLowerCase();
                row.style.display = text.includes(f) ? '' : 'none';
            });
        });
    }

    /* --- Generic delete-confirmation modal ---
       Any link with class .js-delete opens #deleteModal and its href is copied
       onto the modal's confirm button. --- */
    const modal = document.getElementById('deleteModal');
    if (modal) {
        const confirmBtn = modal.querySelector('.js-confirm');
        const close = () => modal.classList.remove('visible');

        document.body.addEventListener('click', (e) => {
            const link = e.target.closest('.js-delete');
            if (link) {
                e.preventDefault();
                confirmBtn.setAttribute('href', link.getAttribute('href'));
                modal.classList.add('visible');
            }
        });
        modal.addEventListener('click', (e) => {
            if (e.target === modal || e.target.closest('.js-cancel')) close();
        });
    }
});
