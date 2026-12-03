// Digital Notice Board Management System - Frontend Utilities

document.addEventListener('DOMContentLoaded', function () {
  // Confirmation prompt for destructive actions
  document.querySelectorAll('[data-confirm]').forEach(function (el) {
    el.addEventListener('submit', function (event) {
      var message = el.getAttribute('data-confirm') || 'Are you sure?';
      if (!window.confirm(message)) {
        event.preventDefault();
      }
    });
  });

  // Auto-dismiss info/success flash alerts after 6 seconds
  setTimeout(function () {
    document.querySelectorAll('.alert-auto-dismiss').forEach(function (alertEl) {
      alertEl.style.transition = 'opacity 0.4s ease';
      alertEl.style.opacity = '0';
      setTimeout(function () {
        alertEl.remove();
      }, 450);
    });
  }, 6000);
});
