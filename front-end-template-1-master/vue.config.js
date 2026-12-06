const crypto = require('crypto');

// webpack 4 内部使用 md4 哈希，Node 17+（OpenSSL 3）默认禁用 md4，会报
// "error:0308010C:digital envelope routines::unsupported"。
// 这里把 md4 替换为 sha256，免去设置 NODE_OPTIONS=--openssl-legacy-provider，
// serve / build 在任意 Node 版本下开箱即用。升级到 webpack 5 / Vite 后可删除。
try {
    crypto.createHash('md4');
} catch (e) {
    const originalCreateHash = crypto.createHash;
    crypto.createHash = (algorithm, options) =>
        originalCreateHash(algorithm === 'md4' ? 'sha256' : algorithm, options);
}

const apiTarget = process.env.MEDICAL_API_TARGET || 'http://127.0.0.1:5000';

module.exports = {
    devServer: {
        host: '127.0.0.1',
        proxy: {
            '/case-events': {
                target: apiTarget,
                ws: true,
                changeOrigin: false,
            },
            '/api': {
                target: apiTarget, // 要代理到的目标服务器
                changeOrigin: true,
                pathRewrite: {
                    '^/api': '', // 可选的路径重写规则
                },
            },
        },
    },
};
