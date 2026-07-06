document.addEventListener('submit', (event) => {
  const form = event.target;
  const message = form.dataset.confirmDelete;

  if (message && !window.confirm(message)) {
    event.preventDefault();
  }
});
