/*
 * Searchable dropdowns for the classic CarGO pages.
 *
 * Any single-choice <select> with more than 10 choices gets a text box in front of it: type to narrow the
 * list, pick with the mouse or the arrow keys and Enter. The <select> itself stays in the page as the real
 * field, so forms, validation and page scripts keep working: they still read and set select.value, and still
 * receive its "change" event.
 *
 * Opt out for one dropdown with data-no-combobox on the <select>.
 */
(function () {
  'use strict';

  var MINIMUM_CHOICES_FOR_SEARCH = 11;
  var enhancedSelects = new WeakMap();
  var nextListId = 0;

  function realChoicesOf(select) {
    return Array.prototype.filter.call(select.options, function (option) { return option.value !== ''; });
  }

  function placeholderOf(select) {
    var emptyOption = Array.prototype.find.call(select.options, function (option) { return option.value === ''; });
    return emptyOption ? emptyOption.textContent.trim() : 'Type to search';
  }

  function shouldEnhance(select) {
    return !select.multiple && select.size <= 1 && !select.hasAttribute('data-no-combobox')
      && !enhancedSelects.has(select) && realChoicesOf(select).length >= MINIMUM_CHOICES_FOR_SEARCH;
  }

  function enhance(select) {
    var wrapper = document.createElement('div');
    wrapper.className = 'cargo-combobox';
    var searchBox = document.createElement('input');
    var choiceList = document.createElement('ul');
    var listId = 'cargo-combobox-list-' + (nextListId += 1);
    var highlightedIndex = -1;
    var visibleChoices = [];

    searchBox.type = 'text';
    searchBox.className = 'form-select cargo-combobox-input';
    searchBox.autocomplete = 'off';
    searchBox.setAttribute('role', 'combobox');
    searchBox.setAttribute('aria-autocomplete', 'list');
    searchBox.setAttribute('aria-expanded', 'false');
    searchBox.setAttribute('aria-controls', listId);
    var labelText = select.getAttribute('aria-label') || (select.labels && select.labels[0] && select.labels[0].textContent.trim());
    if (labelText) searchBox.setAttribute('aria-label', labelText);

    choiceList.id = listId;
    choiceList.className = 'cargo-combobox-list';
    choiceList.setAttribute('role', 'listbox');
    choiceList.hidden = true;

    select.parentNode.insertBefore(wrapper, select);
    wrapper.appendChild(searchBox);
    wrapper.appendChild(choiceList);
    wrapper.appendChild(select);
    select.classList.add('cargo-combobox-source');
    select.setAttribute('tabindex', '-1');

    function selectedText() {
      var selectedOption = select.options[select.selectedIndex];
      return selectedOption && selectedOption.value !== '' ? selectedOption.textContent.trim() : '';
    }

    function showSelectedChoice() {
      searchBox.value = selectedText();
      searchBox.placeholder = placeholderOf(select);
      searchBox.disabled = select.disabled;
    }

    function closeList() {
      choiceList.hidden = true;
      highlightedIndex = -1;
      searchBox.setAttribute('aria-expanded', 'false');
      searchBox.removeAttribute('aria-activedescendant');
    }

    function highlight(index) {
      highlightedIndex = index;
      Array.prototype.forEach.call(choiceList.children, function (item, itemIndex) {
        var isHighlighted = itemIndex === index;
        item.classList.toggle('is-highlighted', isHighlighted);
        if (isHighlighted) {
          searchBox.setAttribute('aria-activedescendant', item.id);
          if (item.scrollIntoView) item.scrollIntoView({ block: 'nearest' });
        }
      });
    }

    function openList(searchText) {
      var wanted = (searchText || '').trim().toLowerCase();
      visibleChoices = realChoicesOf(select).filter(function (option) {
        return !option.disabled && option.textContent.toLowerCase().indexOf(wanted) !== -1;
      });
      choiceList.textContent = '';
      visibleChoices.forEach(function (option, index) {
        var item = document.createElement('li');
        item.id = listId + '-choice-' + index;
        item.className = 'cargo-combobox-choice';
        item.setAttribute('role', 'option');
        item.setAttribute('aria-selected', option.selected ? 'true' : 'false');
        item.textContent = option.textContent.trim();
        // mousedown, not click: the text box must not lose focus before the choice is taken
        item.addEventListener('mousedown', function (event) { event.preventDefault(); choose(option); });
        choiceList.appendChild(item);
      });
      if (!visibleChoices.length) {
        var emptyItem = document.createElement('li');
        emptyItem.className = 'cargo-combobox-empty';
        emptyItem.textContent = 'No match. Check the spelling.';
        choiceList.appendChild(emptyItem);
      }
      choiceList.hidden = false;
      searchBox.setAttribute('aria-expanded', 'true');
      highlight(visibleChoices.length ? Math.max(0, visibleChoices.findIndex(function (option) { return option.selected; })) : -1);
    }

    function choose(option) {
      var valueChanged = select.value !== option.value;
      select.value = option.value;
      showSelectedChoice();
      closeList();
      if (valueChanged) {
        select.dispatchEvent(new Event('input', { bubbles: true }));
        select.dispatchEvent(new Event('change', { bubbles: true }));
      }
    }

    searchBox.addEventListener('focus', function () { searchBox.select(); openList(''); });
    searchBox.addEventListener('click', function () { if (choiceList.hidden) openList(''); });
    searchBox.addEventListener('input', function () { openList(searchBox.value); });
    searchBox.addEventListener('blur', function () { closeList(); showSelectedChoice(); });
    searchBox.addEventListener('keydown', function (event) {
      if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault();
        if (choiceList.hidden) { openList(''); return; }
        if (!visibleChoices.length) return;
        var step = event.key === 'ArrowDown' ? 1 : -1;
        highlight((highlightedIndex + step + visibleChoices.length) % visibleChoices.length);
      } else if (event.key === 'Enter') {
        if (!choiceList.hidden && highlightedIndex >= 0) { event.preventDefault(); choose(visibleChoices[highlightedIndex]); }
      } else if (event.key === 'Escape') {
        if (!choiceList.hidden) { event.preventDefault(); closeList(); showSelectedChoice(); }
      }
    });

    // The label and the browser's "please fill in this field" message point at the <select>: pass focus on.
    select.addEventListener('focus', function () { if (!searchBox.disabled) searchBox.focus(); });
    select.addEventListener('change', showSelectedChoice);
    if (select.form) select.form.addEventListener('reset', function () { setTimeout(showSelectedChoice, 0); });

    // Page scripts set select.value and select.selectedIndex directly, which fires no event: follow those too.
    ['value', 'selectedIndex'].forEach(function (propertyName) {
      var inherited = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, propertyName);
      Object.defineProperty(select, propertyName, {
        configurable: true,
        get: function () { return inherited.get.call(select); },
        set: function (newValue) { inherited.set.call(select, newValue); showSelectedChoice(); },
      });
    });

    // Choices replaced (for example schedules loaded for a campus) or the field switched on or off.
    new MutationObserver(showSelectedChoice).observe(select, { childList: true, subtree: true, attributes: true, attributeFilter: ['disabled'] });

    enhancedSelects.set(select, searchBox);
    showSelectedChoice();
  }

  function enhanceAllIn(root) {
    if (root.nodeType !== 1 && root.nodeType !== 9) return;
    var selects = root.tagName === 'SELECT' ? [root] : root.querySelectorAll('select');
    Array.prototype.forEach.call(selects, function (select) { if (shouldEnhance(select)) enhance(select); });
  }

  function start() {
    enhanceAllIn(document);
    // Dropdowns added later, and dropdowns that gain more than 10 choices after the page has loaded.
    new MutationObserver(function (changes) {
      changes.forEach(function (change) {
        var changedSelect = change.target.closest ? change.target.closest('select') : null;
        if (changedSelect) { if (shouldEnhance(changedSelect)) enhance(changedSelect); return; }
        Array.prototype.forEach.call(change.addedNodes, enhanceAllIn);
      });
    }).observe(document.body, { childList: true, subtree: true });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
