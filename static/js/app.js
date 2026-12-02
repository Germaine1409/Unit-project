(function () {
    const widgets = document.querySelectorAll('[data-game-search-widget]');
    widgets.forEach((widget) => {
        const input = widget.querySelector('[data-game-search-input]');
        const results = widget.querySelector('[data-game-search-results]');
        const form = widget.querySelector('[data-search-form]');
        const selected = widget.querySelector('[data-selected-game]');
        const providerField = widget.querySelector('input[name="provider"]');
        const idField = widget.querySelector('input[name="provider_game_id"]');
        const titleField = widget.querySelector('input[name="game_title"]');
        const thumbField = widget.querySelector('input[name="thumbnail"]');
        let timer;
        let controller;

        function clearResults() { results.innerHTML = ''; results.classList.remove('is-visible'); }
        function showMessage(message, className) { results.innerHTML = `<div class="search-message ${className || ''}">${message}</div>`; results.classList.add('is-visible'); }
        function choose(game) {
            if (providerField) providerField.value = game.provider || 'cheapshark';
            if (idField) idField.value = game.gameID;
            if (titleField) titleField.value = game.external;
            if (thumbField) thumbField.value = game.thumb || '';
            if (selected) {
                selected.replaceChildren();
                const label = document.createElement('span');
                label.textContent = 'Selected:';
                selected.append(label, ` ${game.external}`);
            }
            if (input) input.value = game.external;
            clearResults();
        }
        function render(games) {
            if (!games.length) { showMessage('No matching games found.'); return; }
            results.replaceChildren();
            games.forEach((game) => {
                const button = document.createElement('button');
                button.type = 'button';
                button.className = 'search-result';
                if (game.thumb) {
                    const image = document.createElement('img');
                    image.src = game.thumb;
                    image.alt = '';
                    button.append(image);
                } else {
                    const placeholder = document.createElement('span');
                    placeholder.className = 'result-placeholder';
                    placeholder.textContent = 'G';
                    button.append(placeholder);
                }
                const copy = document.createElement('span');
                const title = document.createElement('strong');
                title.textContent = game.external;
                const id = document.createElement('small');
                const providerLabels = { steam: 'Steam app', rawg: 'RAWG ID', custom: 'Custom entry', cheapshark: 'CheapShark ID' };
                id.textContent = `${providerLabels[game.provider] || 'Game ID'} ${game.gameID}`;
                copy.append(title, id);
                button.append(copy);
                button.addEventListener('click', () => choose(game));
                results.append(button);
            });
            results.classList.add('is-visible');
        }
        async function search() {
            const query = input.value.trim();
            if (query.length < 2) { clearResults(); return; }
            if (controller) controller.abort();
            controller = new AbortController();
            showMessage('Searching…', 'loading');
            try {
                const response = await fetch(`/api/games/search/?q=${encodeURIComponent(query)}`, { signal: controller.signal, headers: { Accept: 'application/json' } });
                const data = await response.json();
                if (!response.ok || data.error) { showMessage(data.error || 'Search failed.', 'error'); return; }
                render(data.games);
            } catch (error) { if (error.name !== 'AbortError') showMessage('Search is temporarily unavailable.', 'error'); }
        }
        input.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(search, 350); });
        if (form) form.addEventListener('submit', (event) => {
            if (idField && !idField.value) {
                event.preventDefault();
                input.focus();
                showMessage('Select a game from the search results first.', 'error');
            }
        });
        document.addEventListener('click', (event) => { if (!widget.contains(event.target)) clearResults(); });
    });
})();
