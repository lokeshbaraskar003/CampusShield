// CampusShield Main Client JavaScript

document.addEventListener('DOMContentLoaded', () => {
    // Auto-dismiss alert notifications after 5 seconds
    setTimeout(() => {
        const alerts = document.querySelectorAll('.alert-dismissible');
        alerts.forEach(alert => {
            const bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        });
    }, 5000);

    // Live clock update for Security Guard header
    const clockEl = document.getElementById('liveClock');
    if (clockEl) {
        setInterval(() => {
            const now = new Date();
            clockEl.textContent = now.toLocaleTimeString('en-IN', { hour12: true });
        }, 1000);
    }

    // Reusable Show / Hide Password toggle
    document.querySelectorAll('.toggle-password-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const group = btn.closest('.input-group');
            const input = group ? group.querySelector('input[type="password"], input[type="text"]') : null;
            if (!input) return;

            const show = input.type === 'password';
            input.type = show ? 'text' : 'password';
            btn.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
            btn.title = show ? 'Hide password' : 'Show password';

            const icon = btn.querySelector('i');
            if (icon) {
                icon.classList.toggle('fa-eye', !show);
                icon.classList.toggle('fa-eye-slash', show);
            }
        });
    });

    // Enforce strictly digits (0-9) on phone fields (no spaces or special characters)
    document.querySelectorAll('.digits-only-phone').forEach(input => {
        input.addEventListener('input', () => {
            input.value = input.value.replace(/[^0-9]/g, '').slice(0, 10);
        });
    });

    // Auto-uppercase ID card / Host ID / Vehicle inputs while preserving cursor position
    document.querySelectorAll('.auto-uppercase-id').forEach(input => {
        input.addEventListener('input', () => {
            const start = input.selectionStart;
            const end = input.selectionEnd;
            const upper = input.value.toUpperCase();
            if (input.value !== upper) {
                input.value = upper;
                if (typeof start === 'number' && typeof end === 'number') {
                    input.setSelectionRange(start, end);
                }
            }
        });
    });

    // Clear any previous split view preference so user dashboard stays simple and clean
    try {
        localStorage.removeItem('cs_dashboard_layout');
    } catch(e){}
});


