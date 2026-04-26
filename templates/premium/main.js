/* ============================================================
   PORTFOLIO — Premium Template JavaScript
   GSAP ScrollTrigger, Canvas Particles, Typed.js, Custom Cursor
   ============================================================ */

(function () {
    'use strict';

    document.addEventListener('DOMContentLoaded', () => {
        // ---- Register GSAP ScrollTrigger ----
        if (typeof gsap !== 'undefined' && typeof ScrollTrigger !== 'undefined') {
            gsap.registerPlugin(ScrollTrigger);
        }

        // ================================================
        // NAVIGATION
        // ================================================
        const navbar = document.querySelector('.navbar');
        const navLinks = document.querySelector('.nav-links');
        const navToggle = document.querySelector('.nav-toggle');
        const navClose = document.querySelector('.nav-close');
        const scrollProgress = document.querySelector('.scroll-progress');

        // Mobile toggle
        if (navToggle) {
            navToggle.addEventListener('click', () => navLinks.classList.add('open'));
        }
        if (navClose) {
            navClose.addEventListener('click', () => navLinks.classList.remove('open'));
        }

        // Smooth scroll & close mobile nav on click
        document.querySelectorAll('.nav-links a[href^="#"]').forEach(link => {
            link.addEventListener('click', (e) => {
                e.preventDefault();
                const target = document.querySelector(link.getAttribute('href'));
                if (target) {
                    target.scrollIntoView({ behavior: 'smooth', block: 'start' });
                    if (typeof ScrollTrigger !== 'undefined') {
                        setTimeout(() => ScrollTrigger.refresh(), 450);
                    }
                }
                navLinks.classList.remove('open');
            });
        });

        // Scroll handler — nav bg, active link, progress bar
        const sections = document.querySelectorAll('.section[id]');
        window.addEventListener('scroll', () => {
            const scrollY = window.scrollY;

            // Navbar background
            navbar.classList.toggle('scrolled', scrollY > 60);

            // Scroll progress
            if (scrollProgress) {
                const docHeight = document.documentElement.scrollHeight - window.innerHeight;
                scrollProgress.style.width = (scrollY / docHeight * 100) + '%';
            }

            // Active nav link
            sections.forEach(section => {
                const top = section.offsetTop - 120;
                const height = section.offsetHeight;
                const id = section.id;
                const link = document.querySelector(`.nav-links a[href="#${id}"]`);
                if (link) {
                    link.classList.toggle('active', scrollY >= top && scrollY < top + height);
                }
            });
        });

        // ================================================
        // BACK TO TOP
        // ================================================
        const backToTop = document.querySelector('.back-to-top');
        if (backToTop) {
            window.addEventListener('scroll', () => {
                backToTop.classList.toggle('visible', window.scrollY > 500);
            });
            backToTop.addEventListener('click', () => {
                window.scrollTo({ top: 0, behavior: 'smooth' });
            });
        }

        // ================================================
        // CUSTOM CURSOR
        // ================================================
        const cursorDot = document.querySelector('.cursor-dot');
        const cursorRing = document.querySelector('.cursor-ring');

        if (cursorDot && cursorRing && window.innerWidth > 768) {
            let mouseX = 0, mouseY = 0;
            let ringX = 0, ringY = 0;

            document.addEventListener('mousemove', (e) => {
                mouseX = e.clientX;
                mouseY = e.clientY;
                cursorDot.style.transform = `translate(${mouseX - 4}px, ${mouseY - 4}px)`;
            });

            // Smooth ring follow
            const followCursor = () => {
                ringX += (mouseX - ringX) * 0.15;
                ringY += (mouseY - ringY) * 0.15;
                cursorRing.style.transform = `translate(${ringX - 20}px, ${ringY - 20}px)`;
                requestAnimationFrame(followCursor);
            };
            followCursor();

            // Hover effect on interactive elements
            document.querySelectorAll('a, button, .project-card, .skill-pill, .contact-card').forEach(el => {
                el.addEventListener('mouseenter', () => cursorRing.classList.add('hover'));
                el.addEventListener('mouseleave', () => cursorRing.classList.remove('hover'));
            });
        }

        // ================================================
        // HERO CANVAS — Particle Network
        // ================================================
        const canvas = document.getElementById('heroCanvas');
        if (canvas) {
            const ctx = canvas.getContext('2d');
            let particles = [];
            let animId;

            const primaryColor = getComputedStyle(document.documentElement)
                .getPropertyValue('--primary').trim() || '#7c3aed';
            const accentColor = getComputedStyle(document.documentElement)
                .getPropertyValue('--accent').trim() || '#06b6d4';

            function hexToRgb(hex) {
                hex = hex.replace('#', '');
                if (hex.length === 3) hex = hex.split('').map(c => c + c).join('');
                const r = parseInt(hex.substring(0, 2), 16);
                const g = parseInt(hex.substring(2, 4), 16);
                const b = parseInt(hex.substring(4, 6), 16);
                return { r, g, b };
            }

            const pRgb = hexToRgb(primaryColor);
            const aRgb = hexToRgb(accentColor);

            function resizeCanvas() {
                canvas.width = canvas.parentElement.offsetWidth;
                canvas.height = canvas.parentElement.offsetHeight;
                initParticles();
            }

            function initParticles() {
                const count = Math.min(Math.floor(canvas.width * canvas.height / 12000), 100);
                particles = [];
                for (let i = 0; i < count; i++) {
                    const useAccent = Math.random() > 0.6;
                    const rgb = useAccent ? aRgb : pRgb;
                    particles.push({
                        x: Math.random() * canvas.width,
                        y: Math.random() * canvas.height,
                        vx: (Math.random() - 0.5) * 0.6,
                        vy: (Math.random() - 0.5) * 0.6,
                        radius: Math.random() * 2 + 1,
                        opacity: Math.random() * 0.5 + 0.15,
                        r: rgb.r, g: rgb.g, b: rgb.b
                    });
                }
            }

            function drawParticles() {
                ctx.clearRect(0, 0, canvas.width, canvas.height);

                // Update & draw particles
                particles.forEach(p => {
                    p.x += p.vx;
                    p.y += p.vy;
                    if (p.x < 0 || p.x > canvas.width) p.vx *= -1;
                    if (p.y < 0 || p.y > canvas.height) p.vy *= -1;

                    ctx.beginPath();
                    ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
                    ctx.fillStyle = `rgba(${p.r},${p.g},${p.b},${p.opacity})`;
                    ctx.fill();
                });

                // Draw connections
                for (let i = 0; i < particles.length; i++) {
                    for (let j = i + 1; j < particles.length; j++) {
                        const dx = particles[i].x - particles[j].x;
                        const dy = particles[i].y - particles[j].y;
                        const dist = Math.sqrt(dx * dx + dy * dy);
                        if (dist < 130) {
                            const alpha = (1 - dist / 130) * 0.15;
                            ctx.strokeStyle = `rgba(${pRgb.r},${pRgb.g},${pRgb.b},${alpha})`;
                            ctx.lineWidth = 0.6;
                            ctx.beginPath();
                            ctx.moveTo(particles[i].x, particles[i].y);
                            ctx.lineTo(particles[j].x, particles[j].y);
                            ctx.stroke();
                        }
                    }
                }

                animId = requestAnimationFrame(drawParticles);
            }

            window.addEventListener('resize', resizeCanvas);
            resizeCanvas();
            drawParticles();
        }

        // ================================================
        // TYPED.JS — Hero Title
        // ================================================
        const typedEl = document.getElementById('typedTarget');
        if (typedEl && typeof Typed !== 'undefined') {
            const stringsAttr = typedEl.getAttribute('data-strings');
            let strings = ['Developer', 'Engineer', 'Creator'];
            if (stringsAttr) {
                try { strings = JSON.parse(stringsAttr); } catch (e) { strings = [stringsAttr]; }
            }
            new Typed(typedEl, {
                strings: strings,
                typeSpeed: 55,
                backSpeed: 35,
                backDelay: 2200,
                loop: true,
                showCursor: true,
                cursorChar: '|'
            });
        }

        // ================================================
        // GSAP SCROLL REVEAL ANIMATIONS
        // ================================================
        if (typeof gsap !== 'undefined' && typeof ScrollTrigger !== 'undefined') {
            // Reveal each section header
            gsap.utils.toArray('.section-header').forEach(header => {
                gsap.from(header, {
                    opacity: 0, y: 30, duration: 0.8,
                    clearProps: 'opacity,transform',
                    immediateRender: false,
                    scrollTrigger: { trigger: header, start: 'top 85%', once: true }
                });
            });

            // Stagger reveal for cards and items
            const staggerGroups = [
                '.skills-grid .skill-group',
                '.projects-grid .project-card',
                '.education-grid .edu-card',
                '.contact-grid .contact-card',
                '.certs-grid .cert-badge',
                '.about-stats .stat-card'
            ];

            staggerGroups.forEach(selector => {
                const items = gsap.utils.toArray(selector);
                if (items.length) {
                    gsap.from(items, {
                        opacity: 0, y: 40, duration: 0.7,
                        stagger: 0.1,
                        clearProps: 'opacity,transform',
                        immediateRender: false,
                        scrollTrigger: { trigger: items[0].parentElement, start: 'top 80%', once: true }
                    });
                }
            });

            // Timeline items — slide in from left
            gsap.utils.toArray('.timeline-item').forEach((item, i) => {
                gsap.from(item, {
                    opacity: 0, x: -40, duration: 0.7,
                    delay: i * 0.1,
                    clearProps: 'opacity,transform',
                    immediateRender: false,
                    scrollTrigger: { trigger: item, start: 'top 85%', once: true }
                });
            });

            // Hero content
            const heroContent = document.querySelector('.hero-content');
            if (heroContent) {
                gsap.from(heroContent.children, {
                    opacity: 0, y: 30, duration: 0.8,
                    stagger: 0.12, delay: 0.3,
                    clearProps: 'opacity,transform',
                    immediateRender: false
                });
            }

            // About text
            const aboutText = document.querySelector('.about-text');
            if (aboutText) {
                gsap.from(aboutText, {
                    opacity: 0, x: -30, duration: 0.8,
                    clearProps: 'opacity,transform',
                    immediateRender: false,
                    scrollTrigger: { trigger: aboutText, start: 'top 80%', once: true }
                });
            }

            window.addEventListener('load', () => ScrollTrigger.refresh());
        }

        // Safety net: if any animated blocks remain hidden, force visibility.
        const visibilitySelectors = [
            '.skills-grid .skill-group',
            '.projects-grid .project-card',
            '.education-grid .edu-card',
            '.contact-grid .contact-card',
            '.certs-grid .cert-badge',
            '.about-stats .stat-card',
            '.timeline-item'
        ];
        setTimeout(() => {
            visibilitySelectors.forEach(selector => {
                document.querySelectorAll(selector).forEach(el => {
                    const computed = window.getComputedStyle(el);
                    if (parseFloat(computed.opacity || '1') < 0.1) {
                        el.style.opacity = '1';
                        el.style.transform = 'none';
                    }
                });
            });
        }, 2200);

        // ================================================
        // COUNTER ANIMATION (Stats)
        // ================================================
        document.querySelectorAll('[data-count]').forEach(el => {
            const target = parseInt(el.getAttribute('data-count'), 10);
            const suffix = el.getAttribute('data-suffix') || '';

            const observer = new IntersectionObserver(entries => {
                entries.forEach(entry => {
                    if (entry.isIntersecting) {
                        let current = 0;
                        const step = Math.max(1, Math.floor(target / 60));
                        const timer = setInterval(() => {
                            current += step;
                            if (current >= target) {
                                current = target;
                                clearInterval(timer);
                            }
                            el.textContent = current + suffix;
                        }, 25);
                        observer.unobserve(el);
                    }
                });
            }, { threshold: 0.5 });

            observer.observe(el);
        });

        // ================================================
        // YEAR IN FOOTER
        // ================================================
        const yearEl = document.getElementById('currentYear');
        if (yearEl) yearEl.textContent = new Date().getFullYear();
    });
})();
