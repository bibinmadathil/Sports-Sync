// ============================================================================
// SportSync: Modern Interactive UI Dialogs & Utilities
// ============================================================================

document.addEventListener("DOMContentLoaded", function() {
    // -------------------------------------------------------------------------
    // 1. Interactive Toast Dialogs for Flash Messages
    // -------------------------------------------------------------------------
    const flashContainer = document.getElementById('flash-messages-data');
    if (flashContainer) {
        const flashItems = flashContainer.querySelectorAll('div[data-message]');
        flashItems.forEach(function(item) {
            const rawCategory = (item.getAttribute('data-category') || 'info').toLowerCase();
            const message = item.getAttribute('data-message') || '';

            let iconType = 'info';
            if (rawCategory === 'success') iconType = 'success';
            else if (rawCategory === 'danger' || rawCategory === 'error') iconType = 'error';
            else if (rawCategory === 'warning') iconType = 'warning';

            if (window.Swal) {
                const Toast = Swal.mixin({
                    toast: true,
                    position: 'top-end',
                    showConfirmButton: false,
                    timer: 4500,
                    timerProgressBar: true,
                    didOpen: (toast) => {
                        toast.addEventListener('mouseenter', Swal.stopTimer);
                        toast.addEventListener('mouseleave', Swal.resumeTimer);
                    }
                });

                Toast.fire({
                    icon: iconType,
                    title: message
                });
            }
        });
    }

    // Auto-hide fallback alert banners
    const alerts = document.querySelectorAll('.alert-dismissible');
    alerts.forEach(function(alert) {
        setTimeout(function() {
            try {
                const bsAlert = new bootstrap.Alert(alert);
                bsAlert.close();
            } catch (e) {}
        }, 5000);
    });

    // -------------------------------------------------------------------------
    // 2. Global Interactive Confirmation Dialog System (Replaces Native Alert/Confirm)
    // -------------------------------------------------------------------------
    document.addEventListener('submit', function(e) {
        const form = e.target;
        if (form.hasAttribute('data-confirm-text') && !form.dataset.confirmed) {
            e.preventDefault();

            const title = form.getAttribute('data-confirm-title') || 'Confirm Action';
            const text = form.getAttribute('data-confirm-text') || 'Are you sure you want to proceed?';
            const icon = form.getAttribute('data-confirm-icon') || 'warning';
            const confirmBtnText = form.getAttribute('data-confirm-btn') || 'Yes, Proceed';
            const confirmBtnClass = form.getAttribute('data-confirm-btn-class') || 'btn-primary';

            showInteractiveDialog({
                title: title,
                text: text,
                icon: icon,
                confirmBtnText: confirmBtnText,
                confirmBtnClass: confirmBtnClass,
                onConfirm: function() {
                    form.dataset.confirmed = 'true';
                    form.submit();
                }
            });
        }
    });

    // Universal Helper for Dialogs
    window.showInteractiveDialog = function(options) {
        const title = options.title || 'Confirm Action';
        const text = options.text || 'Are you sure?';
        const icon = options.icon || 'warning';
        const confirmBtnText = options.confirmBtnText || 'Yes, Proceed';
        const confirmBtnClass = options.confirmBtnClass || 'btn-primary';
        const onConfirm = options.onConfirm || function() {};

        if (window.Swal) {
            let confirmColor = '#2563eb';
            if (confirmBtnClass.includes('danger')) confirmColor = '#dc2626';
            else if (confirmBtnClass.includes('success')) confirmColor = '#16a34a';
            else if (confirmBtnClass.includes('warning')) confirmColor = '#d97706';

            Swal.fire({
                title: title,
                text: text,
                icon: icon,
                showCancelButton: true,
                confirmButtonColor: confirmColor,
                cancelButtonColor: '#6b7280',
                confirmButtonText: confirmBtnText,
                cancelButtonText: 'Cancel',
                reverseButtons: true,
                focusCancel: true
            }).then((result) => {
                if (result.isConfirmed) {
                    onConfirm();
                }
            });
        } else {
            // Bootstrap Modal Fallback
            const modalEl = document.getElementById('interactiveConfirmModal');
            if (modalEl) {
                const titleEl = document.getElementById('interactiveDialogTitle');
                const textEl = document.getElementById('interactiveDialogText');
                const confirmBtn = document.getElementById('interactiveDialogConfirmBtn');
                const iconContainer = document.getElementById('interactiveDialogIcon');

                if (titleEl) titleEl.textContent = title;
                if (textEl) textEl.textContent = text;
                if (confirmBtn) {
                    confirmBtn.textContent = confirmBtnText;
                    confirmBtn.className = 'btn px-4 fw-semibold ' + confirmBtnClass;
                }

                if (iconContainer) {
                    let iconHtml = '<div class="d-inline-flex p-3 rounded-circle bg-warning bg-opacity-10 text-warning fs-1"><i class="fa-solid fa-triangle-exclamation"></i></div>';
                    if (icon === 'error' || confirmBtnClass.includes('danger')) {
                        iconHtml = '<div class="d-inline-flex p-3 rounded-circle bg-danger bg-opacity-10 text-danger fs-1"><i class="fa-solid fa-trash-can"></i></div>';
                    } else if (icon === 'success' || confirmBtnClass.includes('success')) {
                        iconHtml = '<div class="d-inline-flex p-3 rounded-circle bg-success bg-opacity-10 text-success fs-1"><i class="fa-solid fa-circle-check"></i></div>';
                    } else if (icon === 'question') {
                        iconHtml = '<div class="d-inline-flex p-3 rounded-circle bg-info bg-opacity-10 text-info fs-1"><i class="fa-solid fa-circle-question"></i></div>';
                    }
                    iconContainer.innerHTML = iconHtml;
                }

                const bsModal = new bootstrap.Modal(modalEl);
                confirmBtn.onclick = function() {
                    bsModal.hide();
                    onConfirm();
                };
                bsModal.show();
            } else {
                if (window.confirm(text)) {
                    onConfirm();
                }
            }
        }
    };

    // Tooltips
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function(tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
});
