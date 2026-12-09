document.addEventListener('DOMContentLoaded', () => {
  const navButton = document.querySelector('.mobile-toggle');
  const nav = document.querySelector('#primary-nav');

  // Mobile navigation menu.
  if (navButton && nav) {
    const setNav = (open) => {
      navButton.setAttribute('aria-expanded', String(open));
      nav.classList.toggle('nav-open', open);
    };

    navButton.addEventListener('click', () => {
      setNav(navButton.getAttribute('aria-expanded') !== 'true');
    });

    // Close the menu with Escape and when a navigation link is chosen.
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') setNav(false);
    });
    nav.querySelectorAll('a').forEach((link) => {
      link.addEventListener('click', () => setNav(false));
    });
  }

  // Dismissible flash messages.
  document.querySelectorAll('.flash-close').forEach((button) => {
    button.addEventListener('click', () => button.closest('.flash').remove());
  });

  // Confirmation prompts for destructive actions.
  document.querySelectorAll('form[data-confirm]').forEach((form) => {
    form.addEventListener('submit', (event) => {
      if (!window.confirm(form.getAttribute('data-confirm'))) event.preventDefault();
    });
  });
  document.querySelectorAll('button[data-confirm]').forEach((button) => {
    button.addEventListener('click', (event) => {
      if (!window.confirm(button.getAttribute('data-confirm'))) event.preventDefault();
    });
  });
});
