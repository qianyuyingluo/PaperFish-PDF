'use strict';
(() => {
  const url = new URL(location.href);
  const forced = url.searchParams.get('lang');
  const choice = ['en','zh'].includes(forced) ? forced : localStorage.getItem('paperfish.language');
  const en = choice !== 'zh';
  const t = (zh, english) => en ? english : zh;
  window.PFLocale = Object.freeze({
    en, t,
    error: message => en ? window.paperFishEnglishError(message) : message
  });
  document.documentElement.lang = t('zh-CN','en');
  if (!en) {
    document.querySelectorAll('[data-zh]').forEach(el => { el.textContent = el.dataset.zh });
    document.querySelectorAll('[data-zh-label]').forEach(el => el.setAttribute('aria-label', el.dataset.zhLabel));
    document.querySelector('#search').placeholder = '搜索工具，如合并、转 Word、公式识别';
  }
  const picker = document.getElementById('language');
  picker.value = en ? 'en' : 'zh';
  picker.onchange = () => {
    localStorage.setItem('paperfish.language', picker.value);
    const current = new URL(location.href);
    current.searchParams.delete('lang');
    history.replaceState(null,'',current);
    location.reload();
  };
})();
