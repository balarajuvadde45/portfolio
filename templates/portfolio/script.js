/* =====================================================
   Portfolio Agent — Generated Portfolio Script
   Scroll animations, typing effect, smooth navigation
   ===================================================== */

(function () {
    'use strict';

    // ---- Intersection Observer for Reveal Animations ----
    function initRevealAnimations() {
        const observer = new IntersectionObserver(
            (entries) => {
                entries.forEach((entry) => {
                    if (entry.isIntersecting) {
                        entry.target.classList.add('visible');

                        // Animate skill pills within this element
                        const pills = entry.target.querySelectorAll('.skill-pill');
                        pills.forEach((pill) => pill.classList.add('visible'));
                    }
                });
            },
            {
                threshold: 0.1,
                rootMargin: '0px 0px -40px 0px',
            }
        );

        document.querySelectorAll('.reveal-up').forEach((el) => {
            observer.observe(el);
        });
    }

    // ---- Typing Effect for Hero Title ----
    function initTypingEffect() {
        const typingEl = document.getElementById('typingText');
        if (!typingEl) return;

        const fullText = typingEl.getAttribute('data-text') || '';
        let charIndex = 0;
        typingEl.textContent = '';

        function typeChar() {
            if (charIndex < fullText.length) {
                typingEl.textContent += fullText.charAt(charIndex);
                charIndex++;
                setTimeout(typeChar, 60 + Math.random() * 40);
            }
        }

        // Start typing after a brief delay
        setTimeout(typeChar, 800);
    }

    // ---- Smooth Scroll Navigation ----
    function initSmoothScroll() {
        document.querySelectorAll('a[href^="#"]').forEach((anchor) => {
            anchor.addEventListener('click', function (e) {
                e.preventDefault();
                const targetId = this.getAttribute('href');
                const targetEl = document.querySelector(targetId);
                if (targetEl) {
                    targetEl.scrollIntoView({ behavior: 'smooth' });

                    // Close mobile nav if open
                    const navLinks = document.getElementById('navLinks');
                    if (navLinks) navLinks.classList.remove('open');
                }
            });
        });
    }

    // ---- Active Navigation Link ----
    function initActiveNav() {
        const sections = document.querySelectorAll('section[id]');
        const navLinks = document.querySelectorAll('.nav__link');

        const observer = new IntersectionObserver(
            (entries) => {
                entries.forEach((entry) => {
                    if (entry.isIntersecting) {
                        const id = entry.target.getAttribute('id');
                        navLinks.forEach((link) => {
                            link.classList.toggle(
                                'active',
                                link.getAttribute('href') === `#${id}`
                            );
                        });
                    }
                });
            },
            {
                threshold: 0.3,
                rootMargin: '-80px 0px -50% 0px',
            }
        );

        sections.forEach((section) => observer.observe(section));
    }

    // ---- Navbar Scroll Effect ----
    function initNavScroll() {
        const nav = document.getElementById('mainNav');
        if (!nav) return;

        let lastScroll = 0;

        window.addEventListener(
            'scroll',
            () => {
                const currentScroll = window.pageYOffset;
                nav.classList.toggle('scrolled', currentScroll > 50);
                lastScroll = currentScroll;
            },
            { passive: true }
        );
    }

    // ---- Mobile Navigation Toggle ----
    function initMobileNav() {
        const toggle = document.getElementById('navToggle');
        const navLinks = document.getElementById('navLinks');

        if (!toggle || !navLinks) return;

        toggle.addEventListener('click', () => {
            navLinks.classList.toggle('open');

            // Animate hamburger to X
            const spans = toggle.querySelectorAll('span');
            const isOpen = navLinks.classList.contains('open');

            if (isOpen) {
                spans[0].style.transform = 'rotate(45deg) translate(5px, 5px)';
                spans[1].style.opacity = '0';
                spans[2].style.transform = 'rotate(-45deg) translate(5px, -5px)';
            } else {
                spans[0].style.transform = '';
                spans[1].style.opacity = '';
                spans[2].style.transform = '';
            }
        });

        // Close nav when clicking outside
        document.addEventListener('click', (e) => {
            if (
                !toggle.contains(e.target) &&
                !navLinks.contains(e.target) &&
                navLinks.classList.contains('open')
            ) {
                navLinks.classList.remove('open');
                const spans = toggle.querySelectorAll('span');
                spans[0].style.transform = '';
                spans[1].style.opacity = '';
                spans[2].style.transform = '';
            }
        });
    }

    // ---- Subtle Mouse Parallax on Hero ----
    function initParallax() {
        const hero = document.querySelector('.hero');
        const bgGradient = document.getElementById('bgGradient');

        if (!hero || !bgGradient) return;

        hero.addEventListener('mousemove', (e) => {
            const x = (e.clientX / window.innerWidth - 0.5) * 20;
            const y = (e.clientY / window.innerHeight - 0.5) * 20;
            bgGradient.style.transform = `translate(${x}px, ${y}px) scale(1.02)`;
        });

        hero.addEventListener('mouseleave', () => {
            bgGradient.style.transform = '';
        });
    }

    // ---- Initialize Everything ----
    function init() {
        initRevealAnimations();
        initTypingEffect();
        initSmoothScroll();
        initActiveNav();
        initNavScroll();
        initMobileNav();
        initParallax();
    }

    // Run when DOM is ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
