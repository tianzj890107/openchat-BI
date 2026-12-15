export const ASSISTANT_PATH = '/cockpit/assistant';
export const ASSISTANT_NAME = '储小策智能助手';

export function assistantUrl(root) {
  return `${String(root || '').replace(/\/+$/, '')}${ASSISTANT_PATH}`;
}

export function mountAssistant(doc = document) {
  if (!doc.body || doc.getElementById('cockpit-assistant-fab')) return null;
  const root = doc.querySelector('meta[name="app-root"]')?.content || '';
  const url = assistantUrl(root.startsWith('@@') ? '' : root);
  const accounts = new URLSearchParams(doc.location?.search || '').getAll('userAccount');
  const suffix = accounts.length ? '?' + new URLSearchParams(accounts.map(v => ['userAccount', v])) : '';
  const entry = doc.createElement('a');
  entry.id = 'cockpit-assistant-fab';
  entry.className = 'cockpit-assistant-fab';
  entry.href = url + suffix;
  const icon = doc.createElement('span');
  icon.className = 'cockpit-assistant-fab__icon';
  icon.setAttribute('aria-hidden', 'true');
  icon.textContent = 'AI';
  entry.append(icon, ASSISTANT_NAME);
  doc.body.appendChild(entry);

  if (doc.querySelector('meta[name="cockpit-page"]')?.content === 'overview') {
    const sidebar = doc.createElement('aside');
    sidebar.className = 'cockpit-assistant-sidebar';
    sidebar.setAttribute('aria-label', '储小策对话');
    const frame = doc.createElement('iframe');
    frame.title = '储小策对话';
    frame.src = `${url}/sessions${suffix}`;
    sidebar.appendChild(frame);
    doc.body.prepend(sidebar);
    doc.documentElement.classList.add('cockpit-with-assistant-conversation');
  }
  return entry;
}

if (typeof document !== 'undefined') {
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => mountAssistant());
  else mountAssistant();
}
