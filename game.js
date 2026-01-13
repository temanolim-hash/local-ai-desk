// game.js - ИСПРАВЛЕННАЯ ВЕРСИЯ
class CyberHackerGame {
    constructor() {
        console.log('Инициализация игры...');
        
        // Основные ресурсы
        this.crypto = 1000; // Начальный баланс для тестирования
        this.totalHacks = 0;
        this.hackPower = 10;
        this.botnetNodes = 0;
        
        // ВАЖНО: Инициализируем моды ПРАВИЛЬНО
        this.mods = {
            click: { 
                level: 0, 
                basePrice: 100, 
                priceMultiplier: 1.5,
                name: 'OVERCLOCK DRIVER',
                description: 'Increase hack power by +10 CRYPTO'
            },
            auto: { 
                level: 0, 
                basePrice: 500, 
                priceMultiplier: 1.8,
                name: 'BOTNET CONTROLLER',
                description: 'Automated hacking +5 CRYPTO/sec'
            },
            turbo: { 
                level: 0, 
                basePrice: 2000, 
                priceMultiplier: 2.5,
                name: 'QUANTUM BREACH',
                description: 'Double all hack rewards for 60s',
                isActive: false
            },
            boost: { 
                level: 0, 
                basePrice: 1000, 
                priceMultiplier: 2,
                name: 'DATA MINER',
                description: 'Mine encrypted data blocks',
                isActive: false
            }
        };
        
        // Для отладки
        console.log('Моды инициализированы:', this.mods);
        
        // Загружаем сохранение
        this.loadGame();
        
        // Запускаем авто-взлом
        this.startAutoHack();
        
        console.log('Игра инициализирована!');
    }
    
    // Проверяем, существует ли мод
    getMod(modType) {
        if (!this.mods[modType]) {
            console.error(`Мод ${modType} не найден! Доступные моды:`, Object.keys(this.mods));
            throw new Error(`Мод ${modType} не существует`);
        }
        return this.mods[modType];
    }
    
    // Основной взлом
    hack() {
        const earned = this.hackPower;
        this.crypto += earned;
        this.totalHacks++;
        
        this.saveGame();
        this.updateUI();
        return earned;
    }
    
    // Покупка улучшения - ОСНОВНОЙ МЕТОД
    installMod(modType) {
        console.log(`Попытка купить мод: ${modType}`);
        
        try {
            // Получаем мод с проверкой
            const mod = this.getMod(modType);
            const price = this.getModPrice(modType);
            
            console.log(`Цена: ${price}, Крипто: ${this.crypto}, Мод:`, mod);
            
            // Проверяем достаточно ли денег
            if (this.crypto >= price) {
                // Списываем деньги
                this.crypto -= price;
                
                // Увеличиваем уровень
                mod.level += 1;
                
                // Применяем эффекты мода
                switch(modType) {
                    case 'click':
                        this.hackPower += 10;
                        console.log(`Сила взлома увеличена до: ${this.hackPower}`);
                        break;
                        
                    case 'auto':
                        this.botnetNodes += 1;
                        console.log(`Нод ботнета: ${this.botnetNodes}`);
                        break;
                        
                    case 'turbo':
                        // Активируем турбо-режим на 60 секунд
                        console.log('Турбо-режим активирован!');
                        mod.isActive = true;
                        
                        // Сохраняем оригинальную силу
                        const originalPower = this.hackPower;
                        this.hackPower *= 2;
                        
                        // Через 60 секунд отключаем
                        setTimeout(() => {
                            this.hackPower = originalPower;
                            mod.isActive = false;
                            this.updateUI();
                            console.log('Турбо-режим закончился');
                        }, 60000);
                        break;
                        
                    case 'boost':
                        // Мгновенный бонус
                        const bonus = 1000;
                        this.crypto += bonus;
                        console.log(`Получен бонус: +${bonus} CRYPTO`);
                        break;
                }
                
                // Сохраняем игру
                this.saveGame();
                this.updateUI();
                
                console.log(`Мод ${modType} успешно куплен! Уровень: ${mod.level}`);
                return true;
                
            } else {
                console.log(`Недостаточно CRYPTO! Нужно: ${price}, есть: ${this.crypto}`);
                return false;
            }
            
        } catch (error) {
            console.error(`Ошибка покупки мода ${modType}:`, error);
            return false;
        }
    }
    
    // Цена улучшения - ИСПРАВЛЕННЫЙ МЕТОД
    getModPrice(modType) {
        try {
            const mod = this.getMod(modType);
            const price = Math.floor(mod.basePrice * Math.pow(mod.priceMultiplier, mod.level));
            console.log(`Цена мода ${modType}: ${price} (база: ${mod.basePrice}, множитель: ${mod.priceMultiplier}, уровень: ${mod.level})`);
            return price;
        } catch (error) {
            console.error(`Ошибка расчета цены для ${modType}:`, error);
            return 999999; // Большая цена, чтобы не купить
        }
    }
    
    // Авто-взлом
    startAutoHack() {
        setInterval(() => {
            if (this.botnetNodes > 0) {
                const earned = this.botnetNodes * 5;
                this.crypto += earned;
                
                // Авто-сохранение каждые 10 секунд
                if (Date.now() % 10000 < 1000) {
                    this.saveGame();
                }
                
                this.updateUI();
            }
        }, 1000);
    }
    
    // Доход в секунду
    getPerSecond() {
        return this.botnetNodes * 5;
    }
    
    // Сохранение игры
    saveGame() {
        try {
            const gameData = {
                crypto: this.crypto,
                totalHacks: this.totalHacks,
                hackPower: this.hackPower,
                botnetNodes: this.botnetNodes,
                mods: this.mods,
                lastSave: Date.now()
            };
            
            localStorage.setItem('cyberHackerSave', JSON.stringify(gameData));
            console.log('Игра сохранена:', gameData);
            
        } catch (error) {
            console.error('Ошибка сохранения:', error);
        }
    }
    
    // Загрузка игры
    loadGame() {
        try {
            const saved = localStorage.getItem('cyberHackerSave');
            
            if (saved) {
                const data = JSON.parse(saved);
                console.log('Загружаем сохранение:', data);
                
                // Загружаем основные данные
                this.crypto = data.crypto || 1000;
                this.totalHacks = data.totalHacks || 0;
                this.hackPower = data.hackPower || 10;
                this.botnetNodes = data.botnetNodes || 0;
                
                // Загружаем моды, сохраняя структуру по умолчанию
                if (data.mods) {
                    for (const modType in this.mods) {
                        if (data.mods[modType]) {
                            // Сохраняем уровень и активность
                            this.mods[modType].level = data.mods[modType].level || 0;
                            this.mods[modType].isActive = data.mods[modType].isActive || false;
                        }
                    }
                }
                
                console.log('Игра загружена успешно!');
                
            } else {
                console.log('Сохранений нет, начинаем новую игру');
            }
            
        } catch (error) {
            console.error('Ошибка загрузки:', error);
            // Начинаем новую игру при ошибке
            this.crypto = 1000;
            this.totalHacks = 0;
            this.hackPower = 10;
            this.botnetNodes = 0;
        }
    }
    
    // Обновление интерфейса
    updateUI() {
        console.log('Обновление интерфейса...');
        
        // 1. Основные значения
        this.updateElement('balance', Math.floor(this.crypto).toLocaleString());
        this.updateElement('total-clicks', this.totalHacks.toLocaleString());
        this.updateElement('per-second', this.getPerSecond().toLocaleString());
        this.updateElement('click-power', this.hackPower);
        
        // 2. Уровень безопасности (простая формула)
        const securityLevel = Math.floor(this.crypto / 1000);
        this.updateElement('security-level', securityLevel);
        
        // 3. XP бар
        const xpPercent = (this.crypto % 1000) / 10;
        const xpFill = document.getElementById('xp-fill');
        if (xpFill) {
            xpFill.style.width = `${xpPercent}%`;
        }
        
        // 4. Обновляем все моды
        for (const modType in this.mods) {
            this.updateModUI(modType);
        }
        
        // 5. Поток данных
        this.updateElement('data-flow', `${this.getPerSecond() * 10}KB/s`);
        
        console.log('Интерфейс обновлен');
    }
    
    // Обновление элемента по ID
    updateElement(id, value) {
        const element = document.getElementById(id);
        if (element) {
            element.textContent = value;
        } else {
            console.warn(`Элемент #${id} не найден`);
        }
    }
    
    // Обновление интерфейса конкретного мода
    updateModUI(modType) {
        try {
            const mod = this.getMod(modType);
            const price = this.getModPrice(modType);
            
            // Находим элементы
            const priceElement = document.querySelector(`[data-upgrade="${modType}"] .price`);
            const levelElement = document.querySelector(`[data-upgrade="${modType}"] .level`);
            const button = document.querySelector(`[data-upgrade="${modType}"]`);
            
            // Обновляем цену
            if (priceElement) {
                priceElement.textContent = price;
            }
            
            // Обновляем уровень
            if (levelElement) {
                levelElement.textContent = mod.level;
            }
            
            // Обновляем кнопку
            if (button) {
                const canAfford = this.crypto >= price;
                const isActive = mod.isActive || false;
                
                // Отключаем если нельзя купить или уже активен
                button.disabled = !canAfford || isActive;
                
                // Меняем текст если активно
                if (isActive) {
                    const installText = button.querySelector('.install-text');
                    if (installText) {
                        installText.textContent = 'ACTIVE';
                    }
                }
                
                console.log(`Мод ${modType}: цена=${price}, можно купить=${canAfford}, активно=${isActive}`);
            }
            
        } catch (error) {
            console.error(`Ошибка обновления UI для мода ${modType}:`, error);
        }
    }
    
    // Сброс игры
    resetGame() {
        if (confirm('WARNING: This will delete all progress. Continue?')) {
            localStorage.removeItem('cyberHackerSave');
            location.reload();
        }
    }
}

// Делаем класс доступным глобально
window.CyberHackerGame = CyberHackerGame;