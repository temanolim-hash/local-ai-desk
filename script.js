// script.js - Основная логика взаимодействия

let game;

document.addEventListener('DOMContentLoaded', () => {
    // Инициализация игры
    game = new CyberHackerGame();
    
    // Инициализация эффектов
    if (window.cyberEffects) {
        window.cyberEffects.init();
    }
    
    // Интеграция с Telegram
    if (window.Telegram?.WebApp) {
        initTelegramIntegration();
    }
    
    // Обновляем интерфейс
    game.updateUI();
    
    // ========== ОБРАБОТЧИКИ СОБЫТИЙ ==========
    
    // Основной взлом
    const hackButton = document.getElementById('hack-button');
    hackButton.addEventListener('click', (e) => {
        const earned = game.hack();
        
        // Визуальный эффект
        if (window.cyberEffects) {
            window.cyberEffects.createHackEffect(e.clientX, e.clientY, earned);
            
            // Глитч на крипто
            const cryptoElement = document.getElementById('balance');
            window.cyberEffects.createGlitchEffect(cryptoElement);
            
            // Звук
            playSound('click');
        }
        
        game.updateUI();
    });
    
    // Установка модов
    document.querySelectorAll('.mod-install').forEach(btn => {
        btn.addEventListener('click', (e) => {
            const modType = e.target.closest('.mod-install').dataset.upgrade;
            
            if (game.installMod(modType)) {
                // Эффект успешной установки
                if (window.cyberEffects) {
                    window.cyberEffects.showHackModal(`MOD INSTALLED: ${modType.toUpperCase()}`, 1500);
                    window.cyberEffects.pulseElement(e.target.closest('.mod-card'), '#00ff9d');
                    playSound('hack');
                }
            } else {
                // Недостаточно крипто
                if (window.cyberEffects) {
                    window.cyberEffects.showHackModal('INSUFFICIENT CRYPTO', 1500);
                    playSound('alert');
                }
            }
        });
    });
    
    // Сайд-операции
    // Взлом безопасности
    document.getElementById('boost-2x')?.addEventListener('click', () => {
        if (game.securityBreach()) {
            if (window.cyberEffects) {
                window.cyberEffects.showHackModal('SECURITY BREACH INITIATED\n2x MULTIPLIER ACTIVE', 2000);
                playSound('hack');
            }
        } else {
            if (window.cyberEffects) {
                window.cyberEffects.showHackModal('INSUFFICIENT CRYPTO', 1500);
                playSound('alert');
            }
        }
        game.updateUI();
    });
    
    // Рейд данных
    document.getElementById('data-raid-btn')?.addEventListener('click', () => {
        const reward = game.dataRaid();
        if (reward) {
            if (window.cyberEffects) {
                window.cyberEffects.showHackModal(`DATA RAID SUCCESSFUL\n+${reward} CRYPTO`, 2000);
                playSound('hack');
            }
        } else {
            const timeLeft = Math.ceil((game.dataRaidCooldown - Date.now()) / 1000);
            if (window.cyberEffects) {
                window.cyberEffects.showHackModal(`DATA RAID ON COOLDOWN\n${timeLeft}s REMAINING`, 1500);
                playSound('alert');
            }
        }
        game.updateUI();
    });
    
    // Системные кнопки
    document.getElementById('save-btn')?.addEventListener('click', () => {
        game.saveGame();
        if (window.cyberEffects) {
            window.cyberEffects.showHackModal('SYSTEM DATA SAVED', 1500);
            playSound('click');
        }
    });
    
    document.getElementById('export-btn')?.addEventListener('click', () => {
        game.exportData();
        if (window.cyberEffects) {
            window.cyberEffects.showHackModal('DATA EXPORTED TO FILE', 1500);
            playSound('click');
        }
    });
    
    document.getElementById('reset-btn')?.addEventListener('click', () => {
        game.resetGame();
    });
    
    // Табы таблицы лидеров
    document.querySelectorAll('.tab').forEach(tab => {
        tab.addEventListener('click', () => {
            // Убираем активный класс со всех табов
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            // Добавляем активному
            tab.classList.add('active');
            
            // Показываем соответствующую таблицу
            const tabType = tab.dataset.tab;
            showLeaderboardTab(tabType);
        });
    });
    
    // Командная строка
    const cmdInput = document.querySelector('.cmd-input');
    if (cmdInput) {
        cmdInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                processCommand(cmdInput.value);
                cmdInput.value = '';
            }
        });
    }
    
    // Быстрые команды
    document.querySelectorAll('.cmd-opt').forEach(opt => {
        opt.addEventListener('click', () => {
            const command = opt.textContent;
            processCommand(command);
        });
    });
    
    // Модальное окно
    document.querySelector('.modal-close')?.addEventListener('click', () => {
        document.getElementById('hack-modal').style.display = 'none';
    });
    
    // ========== ФУНКЦИИ ==========
    
    function initTelegramIntegration() {
        const tg = Telegram.WebApp;
        tg.expand();
        
        // Получаем данные пользователя
        const user = tg.initDataUnsafe?.user;
        if (user) {
            // Устанавливаем имя
            let userName = user.first_name || '';
            if (user.last_name) {
                userName += ' ' + user.last_name;
            }
            if (user.username) {
                game.playerHandle = `@${user.username}`;
            } else {
                game.playerHandle = userName.toUpperCase().replace(/ /g, '_');
            }
            
            // Обновляем интерфейс
            document.getElementById('username').textContent = game.playerHandle;
            document.getElementById('username').setAttribute('data-text', game.playerHandle);
            
            // Устанавливаем аватар
            const avatar = document.getElementById('avatar');
            if (user.photo_url && avatar) {
                avatar.style.background = `url('${user.photo_url}') center/cover`;
                avatar.innerHTML = '';
            }
        }
        
        // Настраиваем тему
        if (tg.themeParams) {
            document.documentElement.style.setProperty('--neon-blue', tg.themeParams.button_color || '#00f3ff');
            document.documentElement.style.setProperty('--neon-green', tg.themeParams.link_color || '#00ff9d');
        }
    }
    
    function processCommand(command) {
        command = command.trim().toLowerCase();
        
        switch(command) {
            case '/help':
                if (window.cyberEffects) {
                    window.cyberEffects.showHackModal(
                        'AVAILABLE COMMANDS:\n' +
                        '/help - Show this message\n' +
                        '/save - Save game progress\n' +
                        '/export - Export game data\n' +
                        '/reset - Wipe all data\n' +
                        '/leaderboard - Show top hackers',
                        3000
                    );
                }
                break;
                
            case '/save':
                game.saveGame();
                if (window.cyberEffects) {
                    window.cyberEffects.showHackModal('Game saved successfully!', 1500);
                }
                break;
                
            case '/export':
                game.exportData();
                break;
                
            case '/reset':
                game.resetGame();
                break;
                
            case '/leaderboard':
                game.submitToLeaderboard();
                game.updateUI();
                if (window.cyberEffects) {
                    window.cyberEffects.showHackModal('Score submitted to leaderboard!', 1500);
                }
                break;
                
            default:
                if (window.cyberEffects) {
                    window.cyberEffects.showHackModal(`Unknown command: ${command}`, 1500);
                }
        }
    }
    
    function showLeaderboardTab(tabType) {
        // Здесь можно добавить разную логику для разных табов
        game.updateLeaderboard();
    }
    
    function playSound(type) {
        const audio = document.getElementById(`${type}-sound`);
        if (audio) {
            audio.currentTime = 0;
            audio.play().catch(e => console.log('Audio play failed:', e));
        }
    }
    
    // Авто-сохранение каждые 30 секунд
    setInterval(() => {
        game.saveGame();
        // Случайный эффект для immersion
        if (Math.random() > 0.7 && window.cyberEffects) {
            const elements = document.querySelectorAll('.status-item, .mod-card, .op-card');
            const randomElement = elements[Math.floor(Math.random() * elements.length)];
            window.cyberEffects.pulseElement(randomElement);
        }
    }, 30000);
    
    // Периодическое обновление интерфейса
    setInterval(() => {
        game.updateUI();
    }, 1000);
});