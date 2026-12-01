<?php
// SPDX-License-Identifier: AGPL-3.0-or-later

declare(strict_types=1);

namespace Dlp\Sdk\Http;

use Dlp\Sdk\Exceptions\DlpUnavailableException;

/**
 * Envoie une requête HTTP et renvoie [code HTTP, corps de la réponse].
 * Remplaçable dans les tests ou pour utiliser le client HTTP de votre framework.
 */
interface Transport
{
    /**
     * @param array<string, string> $headers
     * @return array{0: int, 1: string}
     * @throws DlpUnavailableException si le moteur est injoignable
     */
    public function send(string $method, string $url, array $headers, ?string $body): array;
}
