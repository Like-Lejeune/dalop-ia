<?php
// SPDX-License-Identifier: AGPL-3.0-or-later

declare(strict_types=1);

namespace Dlp\Sdk;

final class ScanResult
{
    /** @param list<Finding> $findings */
    public function __construct(
        public readonly array $findings,
        public readonly float $riskScore,
        public readonly ?string $maxSeverity,
        public readonly ?string $redacted,
        public readonly float $latencyMs,
    ) {
    }

    public function hasSensitiveData(): bool
    {
        return $this->findings !== [];
    }

    /** @return list<string> types détectés, sans doublon, triés */
    public function types(): array
    {
        $types = array_values(array_unique(array_map(fn (Finding $f) => $f->type, $this->findings)));
        sort($types);

        return $types;
    }
}
