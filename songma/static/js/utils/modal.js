// ================== MODALE DE CONFIRMATION ==================
export function initConfirmModal() {
  const confirmModal = document.getElementById('confirmModal');
  const confirmOverlay = document.getElementById('confirmOverlay');
  const confirmTitle = document.getElementById('confirmTitle');
  const confirmMessage = document.getElementById('confirmMessage');
  const confirmDelete = document.getElementById('confirmDelete');
  const confirmCancel = document.getElementById('confirmCancel');

  let pendingDelete = null;

  function showConfirmDialog(title, message, onConfirm) {
    confirmTitle.textContent = title || 'Confirmer la suppression';
    confirmMessage.textContent = message || 'Cette action est irréversible.';
    pendingDelete = onConfirm;
    
    confirmModal.classList.remove('hidden');
    requestAnimationFrame(() => {
      confirmModal.classList.add('open');
      confirmOverlay.classList.add('open');
    });
  }

  function closeConfirmDialog() {
    confirmModal.classList.remove('open');
    confirmOverlay.classList.remove('open');
    setTimeout(() => {
      confirmModal.classList.add('hidden');
      pendingDelete = null;
    }, 250);
  }

  confirmCancel.addEventListener('click', closeConfirmDialog);
  confirmOverlay.addEventListener('click', closeConfirmDialog);
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeConfirmDialog();
  });

  confirmDelete.addEventListener('click', function() {
    if (pendingDelete) {
      pendingDelete();
      closeConfirmDialog();
    }
  });

  return { showConfirmDialog, closeConfirmDialog };
}