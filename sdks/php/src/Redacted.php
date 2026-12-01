<?php
// SPDX-License-Identifier: AGPL-3.0-or-later

declare(strict_types=1);

namespace Dlp\Sdk;

final class Redacted
{
    /**
     * @param array<string, string> $mapping jeton => valeur d'origine (ne jamais journaliser)
     * @param list<Finding> $findings
     */
    public function __construct(
        public readonly string $text,
        public readonly array $mapping,
        public readonly array $findings,
    ) {
    }
}
