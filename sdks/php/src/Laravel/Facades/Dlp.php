<?php
// SPDX-License-Identifier: AGPL-3.0-or-later

declare(strict_types=1);

namespace Dlp\Sdk\Laravel\Facades;

use Dlp\Sdk\DlpClient;
use Illuminate\Support\Facades\Facade;

/**
 * @method static \Dlp\Sdk\ScanResult scan(string $content, ?string $app = null, string $account = 'unknown', ?string $userHash = null, ?array $layers = null, bool $returnRedacted = false)
 * @method static \Dlp\Sdk\Redacted redact(string $content, ?array $layers = null)
 * @method static \Dlp\Sdk\ProtectSession protect()
 * @method static array health()
 *
 * @see DlpClient
 */
final class Dlp extends Facade
{
    protected static function getFacadeAccessor(): string
    {
        return DlpClient::class;
    }
}
