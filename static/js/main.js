
function getFieldGroup(input) {
    return input.closest('.form-group');
}


function showFieldError(input, message) {
    const group = getFieldGroup(input);
    let errorElement = group.querySelector('.field-error');


    if (!errorElement) {
        errorElement = document.createElement('p');
        errorElement.className = 'field-error';
        errorElement.setAttribute('role', 'alert');
        group.appendChild(errorElement);
    }

    errorElement.textContent = message;
    input.classList.add('is-invalid');
}


function clearFieldError(input) {
    const group = getFieldGroup(input);

    if (!group) {
        return;
    }

    const errorElement = group.querySelector('.field-error');

    if (errorElement) {
        errorElement.remove();
    }

    input.classList.remove('is-invalid');
}


function isValidEmail(email) {
    const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return emailPattern.test(email);
}

function setupPasswordToggles() {
    const toggleButtons = document.querySelectorAll('[data-toggle-password]');

    toggleButtons.forEach(function (button) {
        button.addEventListener('click', function () {

            const passwordInput = document.getElementById(button.dataset.togglePassword);
            if (!passwordInput) {
                return;
            }

            const isHidden = passwordInput.type === 'password';
            passwordInput.type = isHidden ? 'text' : 'password';
            button.textContent = isHidden ? 'Hide' : 'Show';
            button.setAttribute('aria-label', isHidden ? 'Hide password' : 'Show password');
        });
    });
}


function getFieldError(input) {

    const value = input.type === 'password' ? input.value : input.value.trim();

    if (value === '') {
        return 'This field is required.';
    }

    if (input.type === 'email' && !isValidEmail(value)) {
        return 'Please enter a valid email address.';
    }


    if (input.dataset.minLength && value.length < Number(input.dataset.minLength)) {
        return 'Please use at least ' + input.dataset.minLength + ' characters.';
    }


    if (input.dataset.matches) {
        const otherInput = document.getElementById(input.dataset.matches);
        if (otherInput && otherInput.value !== input.value) {
            return 'Passwords do not match.';
        }
    }

    return '';
}

function setupFormValidation() {
    const forms = document.querySelectorAll('form[data-validate]');

    forms.forEach(function (form) {
        const inputs = form.querySelectorAll('input[required]');


        inputs.forEach(function (input) {
            input.addEventListener('input', function () {
                clearFieldError(input);
            });
        });

        form.addEventListener('submit', function (event) {
            let firstInvalidInput = null;

            inputs.forEach(function (input) {
                clearFieldError(input);
                const message = getFieldError(input);

                if (message !== '') {
                    showFieldError(input, message);
                    if (firstInvalidInput === null) {
                        firstInvalidInput = input;
                    }
                }
            });


            if (firstInvalidInput !== null) {
                event.preventDefault();
                firstInvalidInput.focus();
            }

        });
    });
}


function setupMobileMenu() {
    const toggleButton = document.getElementById('nav-toggle');
    const menu = document.getElementById('nav-menu');

    if (!toggleButton || !menu) {
        return;
    }

    toggleButton.addEventListener('click', function () {
        const isOpen = menu.classList.toggle('is-open');
        toggleButton.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
    });
}


function getTodayAsText() {
    const today = new Date();
    const year = today.getFullYear();
    const month = String(today.getMonth() + 1).padStart(2, '0');
    const day = String(today.getDate()).padStart(2, '0');
    return year + '-' + month + '-' + day;
}


function setupSearchForm() {
    const form = document.getElementById('search-form');

    if (!form) {
        return;
    }

    const fromInput = document.getElementById('origin');
    const toInput = document.getElementById('destination');
    const dateInput = document.getElementById('travel_date');

    const todayText = getTodayAsText();

    dateInput.min = todayText;

    form.addEventListener('submit', function (event) {

        const inputs = [fromInput, toInput, dateInput];
        let isValid = true;

        inputs.forEach(function (input) {
            clearFieldError(input);

            if (input.value.trim() === '') {
                showFieldError(input, 'This field is required.');
                isValid = false;
            }
        });

        if (
            isValid &&
            fromInput.value.trim().toLowerCase() ===
            toInput.value.trim().toLowerCase()
        ) {
            showFieldError(
                toInput,
                'Destination must be different from the starting point.'
            );

            isValid = false;
        }

        if (isValid && dateInput.value < todayText) {
            showFieldError(
                dateInput,
                'Please choose today or a future date.'
            );

            isValid = false;
        }

        if (!isValid) {
            event.preventDefault();

            const firstInvalidInput = inputs.find(function (input) {
                return input.classList.contains('is-invalid');
            });

            if (firstInvalidInput) {
                firstInvalidInput.focus();
            }
        }


    });
}



document.addEventListener('DOMContentLoaded', function () {
    setupPasswordToggles();
    setupFormValidation();
    setupMobileMenu();
    setupSearchForm();
});