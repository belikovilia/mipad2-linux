// Полная страница YouTube забивает процессор планшета, мобильная играет плавно.
// YouTube помнит выбор в cookie PREF, но браузер хранит её лишь 7 дней, поэтому выбор возобновляется.
// Выбранную вручную полную версию (app=desktop) не трогаем.
if (location.hostname === 'www.youtube.com' && window.top === window && !location.pathname.startsWith('/embed/') &&
    !/(?:^|;\s*)PREF=[^;]*\bapp=(?:m|desktop)\b/.test(document.cookie)) {
  const u = new URL(location.href);
  u.hostname = 'm.youtube.com';
  u.searchParams.set('persist_app', '1');
  u.searchParams.set('app', 'm');
  location.replace(u);
}
