/**
 * Lazy Image Loader Component
 * Handles lazy loading of images using Intersection Observer with caching
 */

import CONFIG from '../config.js';

export class LazyImageLoader {
    constructor(options = {}) {
        this.threshold = options.threshold || CONFIG.images.lazyLoadThreshold;
        this.observer = null;
        this.loadedImages = new Set();
        
        // Image cache using sessionStorage for persistence across page sections
        this.imageCache = new Map();
        this.cachePrefix = 'visual_diff_img_cache_';
        this.maxCacheSize = options.maxCacheSize || 50; // Max images to cache
        
        // Load cached image URLs from sessionStorage
        this.loadCacheFromStorage();
    }

    /**
     * Initialize lazy loading
     */
    init() {
        if ('IntersectionObserver' in window) {
            this.observer = new IntersectionObserver(
                (entries) => this.handleIntersection(entries),
                { 
                    threshold: this.threshold,
                    rootMargin: '100px' // Start loading 100px before visible
                }
            );

            this.observeImages();
        } else {
            // Fallback: load all images immediately
            this.loadAllImages();
        }
        
        console.log('LazyImageLoader initialized with cache:', this.imageCache.size, 'images');
    }

    /**
     * Handle intersection events
     * @param {Array} entries - Intersection observer entries
     */
    handleIntersection(entries) {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                this.loadImage(entry.target);
                this.observer.unobserve(entry.target);
            }
        });
    }

    /**
     * Observe all lazy images (supports both data-src and direct src with loading="lazy")
     */
    observeImages() {
        // Observe images with data-src attribute
        const lazyImages = document.querySelectorAll('img[data-src]');
        lazyImages.forEach(img => {
            if (!this.loadedImages.has(img)) {
                // Add placeholder styling
                this.addPlaceholder(img);
                this.observer.observe(img);
            }
        });
        
        // Also observe images with loading="lazy" that haven't loaded yet
        const nativeLazyImages = document.querySelectorAll('img[loading="lazy"]:not(.loaded)');
        nativeLazyImages.forEach(img => {
            if (img.src && !this.loadedImages.has(img)) {
                this.setupNativeLazyImage(img);
            }
        });
    }

    /**
     * Setup native lazy loading image with caching
     * @param {HTMLImageElement} img - Image element
     */
    setupNativeLazyImage(img) {
        const src = img.src;
        if (!src) return;
        
        // Check if image is in cache
        if (this.isCached(src)) {
            img.classList.add('loaded');
            this.loadedImages.add(img);
            return;
        }
        
        // Add loading handlers
        img.addEventListener('load', () => {
            img.classList.add('loaded');
            this.loadedImages.add(img);
            this.addToCache(src);
        }, { once: true });
        
        img.addEventListener('error', () => {
            img.classList.add('error');
            this.handleImageError(img);
        }, { once: true });
    }

    /**
     * Add placeholder styling to image
     * @param {HTMLImageElement} img - Image element
     */
    addPlaceholder(img) {
        if (!img.classList.contains('lazy-placeholder')) {
            img.classList.add('lazy-placeholder');
            img.style.backgroundColor = CONFIG.images.placeholderColor || '#f0f0f0';
            img.style.minHeight = '100px';
            img.style.minWidth = '100px';
        }
    }

    /**
     * Load a single image with caching
     * @param {HTMLImageElement} img - Image element
     */
    loadImage(img) {
        if (this.loadedImages.has(img)) return;

        const src = img.dataset.src || img.src;
        if (!src) return;

        // Check cache first
        if (this.isCached(src)) {
            this.applyImageFromCache(img, src);
            return;
        }

        // Show loading state
        img.classList.add('loading');
        img.classList.remove('lazy-placeholder');

        // Create new image to preload
        const tempImg = new Image();

        tempImg.onload = () => {
            img.src = src;
            img.classList.remove('loading');
            img.classList.add('loaded');
            img.style.backgroundColor = '';
            img.style.minHeight = '';
            img.style.minWidth = '';
            this.loadedImages.add(img);

            // Remove data-src attribute
            if (img.dataset.src) {
                delete img.dataset.src;
            }
            
            // Add to cache
            this.addToCache(src);
        };

        tempImg.onerror = () => {
            this.handleImageError(img);
        };

        tempImg.src = src;
    }

    /**
     * Handle image loading error
     * @param {HTMLImageElement} img - Image element
     */
    handleImageError(img) {
        img.classList.remove('loading', 'lazy-placeholder');
        img.classList.add('error');
        img.alt = 'Failed to load image';
        img.style.backgroundColor = '';
        img.style.minHeight = '';
        img.style.minWidth = '';

        // Set error placeholder if configured
        if (CONFIG.images.errorPlaceholder) {
            img.src = CONFIG.images.errorPlaceholder;
        }
    }

    /**
     * Apply cached image
     * @param {HTMLImageElement} img - Image element
     * @param {string} src - Image source URL
     */
    applyImageFromCache(img, src) {
        img.src = src;
        img.classList.remove('loading', 'lazy-placeholder');
        img.classList.add('loaded', 'from-cache');
        img.style.backgroundColor = '';
        img.style.minHeight = '';
        img.style.minWidth = '';
        this.loadedImages.add(img);
        
        if (img.dataset.src) {
            delete img.dataset.src;
        }
    }

    /**
     * Check if image is in cache
     * @param {string} src - Image URL
     * @returns {boolean}
     */
    isCached(src) {
        return this.imageCache.has(src);
    }

    /**
     * Add image to cache
     * @param {string} src - Image URL
     */
    addToCache(src) {
        if (this.imageCache.has(src)) return;
        
        // Limit cache size
        if (this.imageCache.size >= this.maxCacheSize) {
            // Remove oldest entry
            const firstKey = this.imageCache.keys().next().value;
            this.imageCache.delete(firstKey);
        }
        
        this.imageCache.set(src, Date.now());
        this.saveCacheToStorage();
    }

    /**
     * Load cache from sessionStorage
     */
    loadCacheFromStorage() {
        try {
            const cached = sessionStorage.getItem(this.cachePrefix + 'urls');
            if (cached) {
                const urls = JSON.parse(cached);
                urls.forEach(url => this.imageCache.set(url, Date.now()));
            }
        } catch (e) {
            console.warn('Failed to load image cache from storage:', e);
        }
    }

    /**
     * Save cache to sessionStorage
     */
    saveCacheToStorage() {
        try {
            const urls = Array.from(this.imageCache.keys());
            sessionStorage.setItem(this.cachePrefix + 'urls', JSON.stringify(urls));
        } catch (e) {
            console.warn('Failed to save image cache to storage:', e);
        }
    }

    /**
     * Clear cache
     */
    clearCache() {
        this.imageCache.clear();
        try {
            sessionStorage.removeItem(this.cachePrefix + 'urls');
        } catch (e) {
            // Ignore storage errors
        }
    }

    /**
     * Load all images immediately (fallback)
     */
    loadAllImages() {
        const images = document.querySelectorAll('img[data-src]');
        images.forEach(img => this.loadImage(img));
        
        const nativeImages = document.querySelectorAll('img[loading="lazy"]');
        nativeImages.forEach(img => this.setupNativeLazyImage(img));
    }

    /**
     * Refresh observer for new images
     */
    refresh() {
        if (this.observer) {
            this.observeImages();
        } else {
            this.loadAllImages();
        }
    }

    /**
     * Preload an array of image URLs
     * @param {Array<string>} urls - Array of image URLs to preload
     */
    preload(urls) {
        urls.forEach(url => {
            if (!this.isCached(url)) {
                const img = new Image();
                img.onload = () => this.addToCache(url);
                img.src = url;
            }
        });
    }

    /**
     * Get cache statistics
     * @returns {Object} Cache stats
     */
    getCacheStats() {
        return {
            cachedImages: this.imageCache.size,
            loadedElements: this.loadedImages.size,
            maxCacheSize: this.maxCacheSize
        };
    }

    /**
     * Destroy the observer
     */
    destroy() {
        if (this.observer) {
            this.observer.disconnect();
            this.observer = null;
        }
        this.loadedImages.clear();
        // Note: We don't clear cache on destroy to preserve it for next use
    }
}

export default LazyImageLoader;
