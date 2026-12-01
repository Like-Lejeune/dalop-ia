<?php
// SPDX-License-Identifier: AGPL-3.0-or-later

declare(strict_types=1);

namespace Dlp\Sdk;

use Dlp\Sdk\Exceptions\DlpException;
use Dlp\Sdk\Exceptions\DlpUnavailableException;
use Dlp\Sdk\Http\CurlTransport;
use Dlp\Sdk\Http\Transport;

/**
 * Client PHP du moteur de détection.
 *
 *     $dlp = new DlpClient('http://moteur-dlp:8080');
 *     $result = $dlp->scan('Virer 50 000 FCFA au 699 12 34 56', app: 'crm');
 *
 *     $session = $dlp->protect();
 *     $safe = $session->redact($prompt);
 *     $answer = $session->restore(appelerMonLlm($safe));
 *     $session->clear();
 */
final class DlpClient
{
    private readonly Transport $transport;

    public function __construct(
        private readonly string $baseUrl = 'http://localhost:8080',
        ?Transport $transport = null,
        private readonly ?string $apiKey = null,
        float $timeout = 5.0,
    ) {
        $this->transport = $transport ?? new CurlTransport($timeout);
    }

    /** @return array<string, mixed> */
    public function health(): array
    {
        return $this->request('GET', '/health');
    }

    /** @param list<int>|null $layers */
    public function scan(
        string $content,
        ?string $app = null,
        string $account = 'unknown',
        ?string $userHash = null,
        ?array $layers = null,
        bool $returnRedacted = false,
    ): ScanResult {
        $data = $this->request('POST', '/v1/scan', [
            'content' => $content,
            'context' => ['app' => $app, 'account' => $account, 'channel' => 'sdk', 'user_hash' => $userHash],
            'options' => ['layers' => $layers, 'return_redacted' => $returnRedacted],
        ]);

        return new ScanResult(
            array_map([Finding::class, 'fromArray'], $data['findings']),
            (float) $data['risk_score'],
            $data['max_severity'] ?? null,
            $data['redacted'] ?? null,
            (float) $data['latency_ms'],
        );
    }

    /** @param list<int>|null $layers */
    public function redact(string $content, ?array $layers = null): Redacted
    {
        $data = $this->request('POST', '/v1/redact', ['content' => $content, 'layers' => $layers]);

        return new Redacted(
            (string) $data['redacted'],
            (array) $data['mapping'],
            array_map([Finding::class, 'fromArray'], $data['findings']),
        );
    }

    public function protect(): ProtectSession
    {
        return new ProtectSession($this);
    }

    /**
     * @param array<string, mixed>|null $body
     * @return array<string, mixed>
     */
    private function request(string $method, string $path, ?array $body = null): array
    {
        $headers = ['Accept' => 'application/json'];
        $payload = null;
        if ($body !== null) {
            $headers['Content-Type'] = 'application/json; charset=utf-8';
            $payload = json_encode($body, JSON_UNESCAPED_UNICODE | JSON_THROW_ON_ERROR);
        }
        if ($this->apiKey !== null) {
            $headers['Authorization'] = 'Bearer ' . $this->apiKey;
        }

        [$status, $raw] = $this->transport->send($method, rtrim($this->baseUrl, '/') . $path, $headers, $payload);

        if ($status >= 500) {
            throw new DlpUnavailableException("Moteur DaLoP IA en erreur ($status)");
        }
        if ($status >= 400) {
            throw new DlpException("Requête refusée par le moteur ($status) : " . mb_substr($raw, 0, 200));
        }
        try {
            $data = json_decode($raw, true, 512, JSON_THROW_ON_ERROR);
        } catch (\JsonException $e) {
            throw new DlpException('Réponse illisible du moteur DaLoP IA', 0, $e);
        }

        return (array) $data;
    }
}
