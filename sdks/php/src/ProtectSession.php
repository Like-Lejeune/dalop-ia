<?php
// SPDX-License-Identifier: AGPL-3.0-or-later

declare(strict_types=1);

namespace Dlp\Sdk;

/**
 * Masque plusieurs textes avec des jetons cohérents, puis restaure les réponses de l'IA.
 *
 * Le moteur numérote les jetons à chaque appel ; la session les renumérote pour
 * qu'une même valeur garde le même jeton sur toute la conversation.
 */
final class ProtectSession
{
    /** @var array<string, string> jeton de session => valeur d'origine */
    private array $mapping = [];

    /** @var array<string, string> clé (type + valeur normalisée) => jeton de session */
    private array $byValue = [];

    /** @var array<string, int> */
    private array $counters = [];

    /** @var list<Finding> */
    private array $findings = [];

    public function __construct(private readonly DlpClient $client)
    {
    }

    public function redact(string $content): string
    {
        $result = $this->client->redact($content);
        array_push($this->findings, ...$result->findings);

        $renames = [];
        foreach ($result->mapping as $token => $value) {
            $label = preg_match(Tokens::PATTERN, $token, $m) ? $m[1] : $token;
            $key = $label . "\0" . mb_strtolower((string) preg_replace('/\s+/u', '', $value));
            if (!isset($this->byValue[$key])) {
                $this->counters[$label] = ($this->counters[$label] ?? 0) + 1;
                $sessionToken = '[' . $label . '_' . $this->counters[$label] . ']';
                $this->byValue[$key] = $sessionToken;
                $this->mapping[$sessionToken] = $value;
            }
            $renames[$token] = $this->byValue[$key];
        }

        return (string) preg_replace_callback(
            Tokens::PATTERN,
            fn (array $m) => $renames[$m[0]] ?? $m[0],
            $result->text,
        );
    }

    public function restore(string $text): string
    {
        return Tokens::restore($text, $this->mapping);
    }

    /** @return list<Finding> */
    public function findings(): array
    {
        return $this->findings;
    }

    /** Efface les vraies valeurs gardées en mémoire. */
    public function clear(): void
    {
        $this->mapping = [];
        $this->byValue = [];
    }

    /** @return array<string, string> */
    public function mapping(): array
    {
        return $this->mapping;
    }
}
