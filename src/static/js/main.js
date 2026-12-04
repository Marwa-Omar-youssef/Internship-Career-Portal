document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('form[data-confirm]').forEach((form) => {
    form.addEventListener('submit', (event) => {
      if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
  });
  const role = document.querySelector('#account-role');
  const company = document.querySelector('#company-field');
  if (role && company) {
    const update = () => { company.hidden = role.value !== 'Recruiter'; };
    role.addEventListener('change', update);
    update();
  }
});
