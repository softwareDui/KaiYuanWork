const apiTarget = process.env.MEDICAL_API_TARGET || 'http://127.0.0.1:5000';

module.exports = {
    devServer: {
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
