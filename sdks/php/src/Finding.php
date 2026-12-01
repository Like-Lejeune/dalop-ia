<?php
// SPDX-License-Identifier: AGPL-3.0-or-later

declare(strict_types=1);

namespace Dlp\Sdk;

/**
 * Une donnée sensible détectée.
 * Les positions sont en caractères (et non en octets) : utiliser mb_substr().
 */
final class Finding
{
    /** @param array<string, mixed> $detail */
    public function __construct(
        public readonly string $type,
        public readonly int $start,
        public readonly int $end,
        public readonly float $score,
        public readonly int $layer,
        public readonly string $severity,
        public readonly array $detail = [],
    ) {
    }

    /** @param array<string, mixed> $data */
    public static function fromArray(array $data): self
    {
        return new self(
            (string) $data['type'],
            (int) $data['start'],
            (int) $data['end'],
            (float) $data['score'],
            (int) $data['layer'],
            (string) $data['severity'],
            (array) ($data['detail'] ?? []),
        );
    }
}
