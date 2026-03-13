const path = require('path');
const { WebpackManifestPlugin } = require('webpack-manifest-plugin');
const MiniCssExtractPlugin = require('mini-css-extract-plugin');
const TerserPlugin = require('terser-webpack-plugin');
const CssMinimizerPlugin = require('css-minimizer-webpack-plugin');

module.exports = (env, argv) => {
    const isProduction = argv.mode === 'production';

    console.log(`Building in ${argv.mode} mode...`);

    return {
        entry: {
            // Phase 1 - Shared utilities (already modular)
            'utils/modal-manager': './static/js/utils/modal-manager.js',
            'utils/console-logger': './static/js/utils/console-logger.js',
            'utils/api-client': './static/js/utils/api-client.js',
            'utils/error-handler': './static/js/utils/error-handler.js',

            // Phase 2 - Modular main entry points
            'visual-diff/main': './static/visual_diff/js/main.js',
            'visual-diff/reports': './static/visual_diff/js/reports.js',
            'visual-diff/analysis-mode': './static/visual_diff/js/analysis-mode.js',
            
            // Visual Diff utilities
            'visual-diff/validation': './static/visual_diff/js/utils/validation.js',
            'visual-diff/helpers': './static/visual_diff/js/utils/helpers.js',
            'visual-diff/toast': './static/visual_diff/js/utils/toast.js',
            'visual-diff/pagination': './static/visual_diff/js/utils/pagination.js',
            'visual-diff/report-detail': './static/visual_diff/js/report-detail.js',
            
            // Visual Diff components
            'visual-diff/components/reference-url-input': './static/visual_diff/js/components/reference-url-input.js',
            'visual-diff/components/image-viewer': './static/visual_diff/js/components/image-viewer.js',
            'visual-diff/components/lazy-image-loader': './static/visual_diff/js/components/lazy-image-loader.js',
            'visual-diff/components/progress-tracker': './static/visual_diff/js/components/progress-tracker.js',
            'visual-diff/components/report-renderer': './static/visual_diff/js/components/report-renderer.js',
            'visual-diff/components/test-details-modal': './static/visual_diff/js/components/test-details-modal.js',
            
            // Visual Diff services
            'visual-diff/services/visual-diff-api': './static/visual_diff/js/services/visual-diff-api.js',
            'visual-diff/services/polling-service': './static/visual_diff/js/services/polling-service.js',
            'visual-diff/services/task-service': './static/visual_diff/js/services/task-service.js',
            
            // Visual Diff config
            'visual-diff/config': './static/visual_diff/js/config.js',

            'jira/main': './static/jira/js/main.js',
            'jira/customer-defects/main': './static/jira/js/customer-defects/main.js',
            'jira/ready-for-test': './static/jira/js/ready-for-test/main.js',
            'aba/main': './static/aba/javascript/main.js',
            'aba/analysis/main': './static/aba/javascript/analysis/main.js',
            
            // Phase 3 - Refactored ABA modules
            'aba/report/main': './static/aba/javascript/report/main.js',
            'aba/review/main': './static/aba/javascript/review/review-main.js',
            'aba/review/detail': './static/aba/javascript/review/review-detail.js',
            'aba/analytics/report': './static/aba/javascript/analytics/report-analytics.js',
            'aba/analytics/dashboard': './static/aba/javascript/analytics/dashboard.js',
            'aba/user_analytics_dashboard': './static/aba/javascript/user_analytics_dashboard.js',
            'android_result/main': './static/android_result/js/android_results.js',
            'others/downloads': './static/others/js/downloads/main.js',
            'jira/link-defects/main': './static/jira/js/link-defects/main.js',
            'code_migration/main': './static/code_migration/js/code_migration.js',
            'aws_ui/main': './static/aws_ui/js/main.js',

            // CSS bundles
            'css/variables': './static/css/variables.css',
            'css/base': './static/css/base.css',
            'css/navbar': './static/css/navbar.css',
            'css/sidebar': './static/css/sidebar.css',
            'css/components': './static/css/components.css',
            'visual-diff/analysis': './static/visual_diff/css/analysis.css',
            'visual-diff/report': './static/visual_diff/css/report.css',
            'visual-diff/reports-styles': './static/visual_diff/css/reports.css',
            'visual-diff/debug-mode-styles': './static/visual_diff/css/debug-mode.css',
            'android_result/styles': './static/android_result/css/android_results.css',
            'others/downloads-styles': './static/others/css/downloads.css',
            'others/activity-summary': './static/others/js/activity-summary/main.js',
            'others/activity-summary-styles': './static/others/css/activity-summary.css',
            'aba/review': './static/aba/css/aba_review.css',
            'aba/analysis': './static/aba/css/aba_analysis.css',
            'aba/consolidation': './static/aba/css/aba_consolidation.css',
            'aba/user_analytics_dashboard': './static/aba/css/user_analytics_dashboard.css',
            'aba/report_styles': './static/aba/css/report_styles.css',
            'jira/styles': './static/jira/css/jira.css',
            'jira/customer_defects': './static/jira/css/customer_defects.css',
            'jira/ready-for-test-styles': './static/jira/css/ready_for_test.css',
            'jira/link_defects': './static/jira/css/jira_link_defects.css',
            'code_migration/styles': './static/code_migration/css/code_migration.css',
            'aws_ui/styles': './static/aws_ui/css/aws-operations.css',
        },

        output: {
            path: path.resolve(__dirname, 'static/dist'),
            filename: isProduction
                ? 'js/[name].[contenthash:8].js'
                : 'js/[name].js',
            chunkFilename: isProduction
                ? 'js/[name].[contenthash:8].chunk.js'
                : 'js/[name].chunk.js',
            clean: true,
            publicPath: '/static/dist/',
        },

        module: {
            rules: [
                {
                    test: /\.css$/,
                    use: [
                        MiniCssExtractPlugin.loader,
                        'css-loader'
                    ]
                }
                // Removed babel-loader - modern browsers support ES6 natively
                // If you need IE11 support, install babel-loader and @babel/preset-env
            ]
        },

        plugins: [
            new WebpackManifestPlugin({
                fileName: 'manifest.json',
                publicPath: '/static/dist/',
                generate: (seed, files) => {
                    return files.reduce((manifest, file) => {
                        manifest[file.name] = file.path;
                        return manifest;
                    }, seed);
                },
            }),
            new MiniCssExtractPlugin({
                filename: isProduction
                    ? 'css/[name].[contenthash:8].css'
                    : 'css/[name].css'
            })
        ],

        optimization: {
            minimize: isProduction,
            minimizer: [
                new TerserPlugin({
                    terserOptions: {
                        compress: {
                            drop_console: isProduction,
                            drop_debugger: isProduction,
                        },
                        output: {
                            comments: false,
                        },
                    },
                    extractComments: false,
                }),
                new CssMinimizerPlugin(),
            ],
            splitChunks: {
                chunks: 'all',
                cacheGroups: {
                    vendor: {
                        test: /[\\/]node_modules[\\/]/,
                        name: 'vendors',
                        priority: 10,
                    },
                    common: {
                        minChunks: 2,
                        priority: 5,
                        reuseExistingChunk: true,
                        name: 'common',
                    },
                },
            },
            runtimeChunk: 'single',
        },

        resolve: {
            extensions: ['.js', '.json'],
            alias: {
                '@utils': path.resolve(__dirname, 'static/js/utils'),
                '@components': path.resolve(__dirname, 'static/components'),
            }
        },

        devtool: isProduction ? 'source-map' : 'eval-source-map',

        stats: {
            colors: true,
            modules: false,
            children: false,
            chunks: false,
            chunkModules: false
        },

        performance: {
            hints: isProduction ? 'warning' : false,
            maxEntrypointSize: 512000,
            maxAssetSize: 512000
        },

        watchOptions: {
            ignored: /node_modules/,
            poll: 1000, // Check for changes every second
        }
    };
};
