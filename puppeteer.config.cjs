const { existsSync } = require('node:fs');
const { join } = require('node:path');

// 优先用环境变量，否则按常见安装路径探测 Chrome / Edge
// 注意：本机 Edge headless 启动失败（stderr 为空，疑某次更新后损坏），故 Chrome 排前
const candidates = [
  process.env.PUPPETEER_EXECUTABLE_PATH,
  join(process.env.ProgramFiles || 'C:\\Program Files', 'Google\\Chrome\\Application\\chrome.exe'),
  join(process.env['ProgramFiles(x86)'] || 'C:\\Program Files (x86)', 'Google\\Chrome\\Application\\chrome.exe'),
  join(process.env['ProgramFiles(x86)'] || 'C:\\Program Files (x86)', 'Microsoft\\Edge\\Application\\msedge.exe'),
  join(process.env.ProgramFiles || 'C:\\Program Files', 'Microsoft\\Edge\\Application\\msedge.exe'),
  join(process.env.LOCALAPPDATA || '', 'Microsoft\\Edge\\Application\\msedge.exe'),
].filter(Boolean);

const executablePath = candidates.find(existsSync);

module.exports = {
  // 安装时不下载 Chrome for Testing（国内网络容易卡住），直接用系统 Edge/Chrome
  skipDownload: true,
  skipChromeDownload: true,
  ...(executablePath ? { executablePath } : {}),
};
