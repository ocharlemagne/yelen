import { initConfirmModal } from '../utils/modal.js';

document.addEventListener('DOMContentLoaded', function () {
  const { showConfirmDialog } = initConfirmModal();

  // ================== BOUTON SUPPRIMER ==================
  document.querySelectorAll('.btn-delete-client').forEach(btn => {
    btn.addEventListener('click', function(e) {
      e.stopPropagation();
      
      const id = this.dataset.id;
      const nom = this.dataset.nom;
      
      if (!id) return;
      
      showConfirmDialog(
        `Supprimer "${nom}" ?`,
        `Le client "${nom}" sera définitivement supprimé. Cette action est irréversible.`,
        function() {
          const form = document.createElement('form');
          form.method = 'POST';
          form.action = "{% url 'clients:supprimer' 0 %}".replace('0', id);
          
          const csrf = document.createElement('input');
          csrf.type = 'hidden';
          csrf.name = 'csrfmiddlewaretoken';
          csrf.value = document.querySelector('[name=csrfmiddlewaretoken]').value;
          form.appendChild(csrf);
          
          document.body.appendChild(form);
          form.submit();
        }
      );
    });
  });

  // ... le reste de ton code (slideover, import, etc.)
});