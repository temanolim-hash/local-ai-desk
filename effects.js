// effects.js - Визуальные эффекты для киберпанк стиля

class CyberEffects {
    constructor() {
        this.particles = [];
        this.init();
    }
    
    init() {
        this.createParticles();
        this.setupEventListeners();
        this.startAnimations();
    }
    
    // Создание частиц для фона
    createParticles() {
        const particlesContainer = document.querySelector('.particles');
        if (!particlesContainer) return;
        
        for (let i = 0; i < 50; i++) {
            const particle = document.createElement('div');
            particle.className = 'particle';
            
            // Случайные параметры
            const size = Math.random() * 3 + 1;
            const posX = Math.random() * 100;
            const posY = Math.random() * 100;
            const duration = Math.random() * 10 + 5;
            const delay = Math.random() * 5;
            const color = Math.random() > 0.5 ? '#00f3ff' : '#ff00ff';
            
            particle.style.cssText = `
                position: absolute;
                width: ${size}px;
                height: ${size}px;
                background: ${color};
                border-radius: 50%;
                left: ${posX}%;
                top: ${posY}%;
                opacity: ${Math.random() * 0.5 + 0.2};
                box-shadow: 0 0 10px ${color};
                animation: floatParticle ${duration}s linear ${delay}s infinite;
            `;
            
            particlesContainer.appendChild(particle);
            this.particles.push(particle);
        }
    }
    
    // Эффект при клике
    createHackEffect(x, y, value) {
        const effect = document.createElement('div');
        effect.className = 'click-effect';
        effect.textContent = `+${value}`;
        effect.style.left = `${x}px`;
        effect.style.top = `${y}px`;
        
        document.body.appendChild(effect);
        
        // Удаляем через 1 секунду
        setTimeout(() => {
            effect.remove();
        }, 1000);
    }
    
    // Эффект глитча
    createGlitchEffect(element) {
        if (!element) return;
        
        const originalText = element.textContent;
        const glitchChars = '!@#$%^&*()_+-=[]{}|;:,.<>?/~`';
        
        // Создаем несколько быстрых изменений текста
        let iterations = 0;
        const maxIterations = 10;
        
        const glitchInterval = setInterval(() => {
            iterations++;
            
            // Создаем глитч-текст
            let glitchText = '';
            for (let i = 0; i < originalText.length; i++) {
                if (Math.random() > 0.7) {
                    glitchText += glitchChars[Math.floor(Math.random() * glitchChars.length)];
                } else {
                    glitchText += originalText[i];
                }
            }
            
            element.textContent = glitchText;
            
            // Возвращаем оригинальный текст
            setTimeout(() => {
                element.textContent = originalText;
            }, 50);
            
            // Останавливаем через maxIterations
            if (iterations >= maxIterations) {
                clearInterval(glitchInterval);
                element.textContent = originalText;
            }
        }, 100);
    }
    
    // Анимация прогресса
    animateProgress(element, from, to, duration = 1000) {
        let start = null;
        const elementToAnimate = element;
        
        const step = (timestamp) => {
            if (!start) start = timestamp;
            const progress = timestamp - start;
            const percentage = Math.min(progress / duration, 1);
            
            const currentValue = Math.floor(from + (to - from) * percentage);
            elementToAnimate.textContent = currentValue.toLocaleString();
            
            if (progress < duration) {
                requestAnimationFrame(step);
            } else {
                elementToAnimate.textContent = to.toLocaleString();
            }
        };
        
        requestAnimationFrame(step);
    }
    
    // Эффект взлома (модальное окно)
    showHackModal(message, duration = 3000) {
        const modal = document.getElementById('hack-modal');
        const messageElement = document.getElementById('hack-message');
        const progressBar = document.querySelector('.progress-fill');
        
        if (!modal || !messageElement) return;
        
        // Устанавливаем сообщение
        messageElement.textContent = message;
        
        // Показываем модалку
        modal.style.display = 'flex';
        
        // Анимация прогресс-бара
        progressBar.style.width = '0%';
        setTimeout(() => {
            progressBar.style.width = '100%';
        }, 10);
        
        // Закрываем через duration
        setTimeout(() => {
            modal.style.display = 'none';
            progressBar.style.width = '0%';
        }, duration);
    }
    
    // Эффект неонового свечения
    pulseElement(element, color = '#00f3ff') {
        if (!element) return;
        
        const originalBoxShadow = element.style.boxShadow;
        const originalBorder = element.style.borderColor;
        
        // Пульсация
        element.style.boxShadow = `0 0 20px ${color}`;
        element.style.borderColor = color;
        
        // Возвращаем через 300ms
        setTimeout(() => {
            element.style.boxShadow = originalBoxShadow;
            element.style.borderColor = originalBorder;
        }, 300);
    }
    
    // Стрим данных
    createDataStream() {
        const stream = document.querySelector('.data-stream');
        if (!stream) return;
        
        // Очищаем предыдущий стрим
        stream.innerHTML = '';
        
        // Создаем новые элементы потока данных
        for (let i = 0; i < 20; i++) {
            const dataBit = document.createElement('div');
            dataBit.className = 'data-bit';
            
            const left = Math.random() * 100;
            const delay = Math.random() * 2;
            const height = Math.random() * 20 + 10;
            const speed = Math.random() * 3 + 2;
            
            dataBit.style.cssText = `
                position: absolute;
                left: ${left}%;
                width: 2px;
                height: ${height}px;
                background: linear-gradient(to bottom, transparent, #00ff9d, transparent);
                opacity: ${Math.random() * 0.5 + 0.3};
                animation: dataFlow ${speed}s linear ${delay}s infinite;
            `;
            
            stream.appendChild(dataBit);
        }
    }
    
    // Настройка обработчиков событий
    setupEventListeners() {
        document.addEventListener('click', (e) => {
            if (e.target.closest('#hack-button')) {
                this.createHackEffect(e.clientX, e.clientY, 10);
                
                // Глитч на балансе
                const balanceElement = document.getElementById('balance');
                this.createGlitchEffect(balanceElement);
                
                // Пульсация кнопки
                this.pulseElement(e.target.closest('#hack-button'), '#00ff9d');
            }
        });
        
        // Эффекты для кнопок улучшений
        document.addEventListener('mouseover', (e) => {
            if (e.target.closest('.mod-install') && !e.target.closest('.mod-install').disabled) {
                this.pulseElement(e.target.closest('.mod-card'), '#ff00ff');
            }
        });
    }
    
    // Запуск анимаций
    startAnimations() {
        this.createDataStream();
        
        // Периодически обновляем стрим данных
        setInterval(() => {
            this.createDataStream();
        }, 5000);
        
        // Добавляем стили для анимаций
        this.addAnimationStyles();
    }
    
    // Добавляем CSS анимации
    addAnimationStyles() {
        const style = document.createElement('style');
        style.textContent = `
            @keyframes floatParticle {
                0% {
                    transform: translateY(0) translateX(0);
                    opacity: 0;
                }
                10% {
                    opacity: 1;
                }
                90% {
                    opacity: 1;
                }
                100% {
                    transform: translateY(-100px) translateX(${Math.random() * 20 - 10}px);
                    opacity: 0;
                }
            }
            
            @keyframes dataFlow {
                0% {
                    top: -20%;
                }
                100% {
                    top: 120%;
                }
            }
        `;
        document.head.appendChild(style);
    }
}

// Инициализация эффектов при загрузке
document.addEventListener('DOMContentLoaded', () => {
    window.cyberEffects = new CyberEffects();
});