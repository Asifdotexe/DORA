// Dynamic copyright year
const copyYearEl = document.getElementById('copy-year');
if (copyYearEl) {
    copyYearEl.textContent = String(new Date().getFullYear());
}

// Smooth scrolling for navigation links
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
        e.preventDefault();

        const href = this.getAttribute('href');
        if (!href || href === '#') return;

        const target = document.querySelector(href);
        if (target) {
            target.scrollIntoView({
                behavior: 'smooth'
            });
        }
    });
});

// CommandCopy pills (KeyReveal-inspired, always-visible command text)
const ICON_COPY = '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>';
const ICON_TICK = '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>';
const ICON_FAIL = '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>';

document.querySelectorAll('.cmd-pill__btn[data-copy-target]').forEach(btn => {
    btn.innerHTML = ICON_COPY;
    let serial = 0;
    let timerId = 0;

    btn.addEventListener('click', async () => {
        const targetEl = document.getElementById(btn.dataset.copyTarget);
        const feedback = btn.parentElement.querySelector('.cmd-pill__feedback');
        if (!targetEl || !feedback) return;

        const req = ++serial;
        clearTimeout(timerId);
        const text = targetEl.textContent.trim();

        try {
            await navigator.clipboard.writeText(text);
            if (req !== serial) return;
            btn.innerHTML = ICON_TICK;
            btn.classList.add('is-copied');
            feedback.textContent = 'Copied';
            feedback.classList.add('is-visible');
        } catch {
            if (req !== serial) return;
            btn.innerHTML = ICON_FAIL;
            btn.classList.remove('is-copied');
            feedback.textContent = 'Copy failed';
            feedback.classList.add('is-visible');
        }

        timerId = setTimeout(() => {
            if (req !== serial) return;
            btn.innerHTML = ICON_COPY;
            btn.classList.remove('is-copied');
            feedback.classList.remove('is-visible');
            feedback.textContent = '';
        }, 1400);
    });
});

// Simple fade-in animation on scroll
const observerOptions = {
    threshold: 0.1
};

const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
        if (entry.isIntersecting) {
            entry.target.classList.add('visible');
            observer.unobserve(entry.target);
        }
    });
}, observerOptions);

document.querySelectorAll('.feature-card, .step').forEach(el => {
    el.style.opacity = '0';
    el.style.transform = 'translateY(20px)';
    el.style.transition = 'opacity 0.6s ease, transform 0.6s ease';
    observer.observe(el);
});

// Add visible class styling
const style = document.createElement('style');
style.textContent = `
    .visible {
        opacity: 1 !important;
        transform: translateY(0) !important;
    }
`;
document.head.appendChild(style);

// Mobile Nav Toggle
const navToggle = document.getElementById('navToggle');
const navLinks = document.getElementById('navLinks');

if (navToggle) {
    navToggle.addEventListener('click', () => {
        navLinks.classList.toggle('active');

        // Change icon
        const icon = navToggle.querySelector('i');
        if (navLinks.classList.contains('active')) {
            icon.classList.remove('fa-bars');
            icon.classList.add('fa-times');
        } else {
            icon.classList.remove('fa-times');
            icon.classList.add('fa-bars');
        }
    });

    // Close menu when clicking a link
    navLinks.querySelectorAll('a').forEach(link => {
        link.addEventListener('click', () => {
            navLinks.classList.remove('active');
            navToggle.querySelector('i').classList.add('fa-bars');
            navToggle.querySelector('i').classList.remove('fa-times');
        });
    });
}
