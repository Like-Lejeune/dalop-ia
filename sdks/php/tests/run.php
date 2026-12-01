<?php
// SPDX-License-Identifier: AGPL-3.0-or-later

/**
 * Tests du SDK PHP, sans dépendance (pas besoin de PHPUnit).
 *
 *   php tests/run.php                                   tests unitaires (moteur simulé)
 *   DLP_URL=http://localhost:8080 php tests/run.php      + tests contre le vrai moteur
 *   (PowerShell : $env:DLP_URL = "http://localhost:8080"; php tests/run.php)
 */

declare(strict_types=1);

use Dlp\Sdk\DlpClient;
use Dlp\Sdk\Exceptions\DlpException;
use Dlp\Sdk\Exceptions\DlpUnavailableException;
use Dlp\Sdk\Http\Transport;
use Dlp\Sdk\Tokens;

$autoload = __DIR__ . '/../vendor/autoload.php';
if (is_file($autoload)) {
    require $autoload;
} else {
    spl_autoload_register(function (string $class): void {
        $prefix = 'Dlp\\Sdk\\';
        if (str_starts_with($class, $prefix)) {
            $file = __DIR__ . '/../src/' . str_replace('\\', '/', substr($class, strlen($prefix))) . '.php';
            if (is_file($file)) {
                require $file;
            }
        }
    });
}

final class FakeTransport implements Transport
{
    /** @var list<array{method: string, url: string, body: ?array}> */
    public array $calls = [];

    /** @param callable(string, string, ?array): array{0: int, 1: string} $handler */
    public function __construct(private $handler)
    {
    }

    public function send(string $method, string $url, array $headers, ?string $body): array
    {
        $decoded = $body === null ? null : json_decode($body, true);
        $this->calls[] = ['method' => $method, 'url' => $url, 'body' => $decoded];

        return ($this->handler)($method, $url, $decoded);
    }
}

$passed = 0;
$failed = 0;

function check(string $name, callable $test): void
{
    global $passed, $failed;
    try {
        $test();
        $passed++;
        echo "  ok    $name\n";
    } catch (Throwable $e) {
        $failed++;
        echo "  ÉCHEC $name : " . $e->getMessage() . "\n";
    }
}

function same(mixed $expected, mixed $actual): void
{
    if ($expected !== $actual) {
        throw new RuntimeException('attendu ' . var_export($expected, true) . ', obtenu ' . var_export($actual, true));
    }
}

/** Moteur simulé : masque les numéros 6XXXXXXXX comme le ferait le vrai. */
function fakeEngine(): FakeTransport
{
    return new FakeTransport(function (string $method, string $url, ?array $body): array {
        if (str_ends_with($url, '/v1/redact')) {
            preg_match_all('/6\d{8}/', $body['content'], $m);
            $mapping = [];
            $text = $body['content'];
            foreach (array_values(array_unique($m[0])) as $i => $phone) {
                $token = '[TELEPHONE_' . ($i + 1) . ']';
                $mapping[$token] = $phone;
                $text = str_replace($phone, $token, $text);
            }
            return [200, json_encode(['redacted' => $text, 'mapping' => $mapping, 'findings' => [], 'latency_ms' => 0.1])];
        }
        if (str_ends_with($url, '/v1/scan')) {
            return [200, json_encode([
                'findings' => [['type' => 'CM_PHONE', 'start' => 3, 'end' => 12, 'score' => 0.9, 'layer' => 1,
                                'severity' => 'high', 'detail' => ['operator_hint' => 'Orange']]],
                'risk_score' => 0.72, 'max_severity' => 'high', 'redacted' => null, 'latency_ms' => 0.2,
            ])];
        }
        return [404, '{}'];
    });
}

echo "SDK PHP — tests unitaires\n";

check('scan décode les détections', function () {
    $transport = fakeEngine();
    $result = (new DlpClient('http://dlp/', $transport))->scan('Tél 699123456', app: 'crm');
    same(['CM_PHONE'], $result->types());
    same('Orange', $result->findings[0]->detail['operator_hint']);
    same('http://dlp/v1/scan', $transport->calls[0]['url']);
    same('crm', $transport->calls[0]['body']['context']['app']);
    same('sdk', $transport->calls[0]['body']['context']['channel']);
});

check('restauration locale des jetons', function () {
    same('Appeler 699 puis [INCONNU_1]', Tokens::restore('Appeler [TELEPHONE_1] puis [INCONNU_1]', ['[TELEPHONE_1]' => '699']));
    same('rien à faire', Tokens::restore('rien à faire', []));
});

check('session : jetons cohérents entre plusieurs appels', function () {
    $session = (new DlpClient('http://dlp', fakeEngine()))->protect();
    same('Client au [TELEPHONE_1]', $session->redact('Client au 699123456'));
    same('Nouveau [TELEPHONE_2], ancien [TELEPHONE_1]', $session->redact('Nouveau 677000111, ancien 699123456'));
    same('Appeler 677000111 puis 699123456', $session->restore('Appeler [TELEPHONE_2] puis [TELEPHONE_1]'));
    $session->clear();
    same([], $session->mapping());
});

check('texte UTF-8 conservé', function () {
    $session = (new DlpClient('http://dlp', fakeEngine()))->protect();
    same('Numéro de l’abonnée : [TELEPHONE_1] — merci', $session->redact('Numéro de l’abonnée : 699123456 — merci'));
});

check('erreur 5xx => DlpUnavailableException', function () {
    $client = new DlpClient('http://dlp', new FakeTransport(fn () => [503, 'down']));
    try {
        $client->scan('x');
        throw new RuntimeException('aucune exception');
    } catch (DlpUnavailableException) {
    }
});

check('erreur 4xx => DlpException (pas Unavailable)', function () {
    $client = new DlpClient('http://dlp', new FakeTransport(fn () => [422, '{"detail":"x"}']));
    try {
        $client->redact('x');
        throw new RuntimeException('aucune exception');
    } catch (DlpUnavailableException) {
        throw new RuntimeException('mauvais type d’exception');
    } catch (DlpException) {
    }
});

$url = getenv('DLP_URL');
if ($url) {
    echo "\nSDK PHP — tests contre le moteur réel ($url)\n";
    $client = new DlpClient($url);

    check('health', fn () => same('ok', $client->health()['status']));

    check('scan réel', function () use ($client) {
        $result = $client->scan('Virer 50 000 FCFA au +237 699 12 34 56', returnRedacted: true);
        same(['AMOUNT', 'CM_PHONE'], $result->types());
        same('Virer [MONTANT_1] au [TELEPHONE_1]', $result->redacted);
    });

    check('positions en caractères (mb_substr)', function () use ($client) {
        $text = 'Écrivez à l’agent : 699123456';
        $finding = $client->scan($text)->findings[0];
        same('699123456', mb_substr($text, $finding->start, $finding->end - $finding->start));
    });

    check('session réelle', function () use ($client) {
        $session = $client->protect();
        $safe = $session->redact('Mon numéro est 699123456');
        same('Mon numéro est [TELEPHONE_1]', $safe);
        same('Je vous rappelle au 699123456.', $session->restore('Je vous rappelle au [TELEPHONE_1].'));
    });

    check('moteur injoignable', function () {
        try {
            (new DlpClient('http://127.0.0.1:9'))->health();
            throw new RuntimeException('aucune exception');
        } catch (DlpUnavailableException) {
        }
    });
}

echo "\n$passed réussi(s), $failed échec(s)\n";
exit($failed === 0 ? 0 : 1);
