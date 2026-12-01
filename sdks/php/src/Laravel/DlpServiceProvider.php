<?php
// SPDX-License-Identifier: AGPL-3.0-or-later

declare(strict_types=1);

namespace Dlp\Sdk\Laravel;

use Dlp\Sdk\DlpClient;
use Illuminate\Support\ServiceProvider;

/**
 * Enregistre DlpClient dans le conteneur Laravel (découverte automatique via composer.json).
 *
 * Publication de la configuration :
 *   php artisan vendor:publish --tag=dlp-config
 */
final class DlpServiceProvider extends ServiceProvider
{
    public function register(): void
    {
        $this->mergeConfigFrom(__DIR__ . '/../../config/dlp.php', 'dlp');

        $this->app->singleton(DlpClient::class, function ($app) {
            $config = $app['config']->get('dlp');

            return new DlpClient(
                baseUrl: (string) $config['url'],
                apiKey: $config['api_key'] ?: null,
                timeout: (float) $config['timeout'],
            );
        });
        $this->app->alias(DlpClient::class, 'dlp');
    }

    public function boot(): void
    {
        $this->publishes([__DIR__ . '/../../config/dlp.php' => config_path('dlp.php')], 'dlp-config');
    }
}
