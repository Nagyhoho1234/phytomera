using System.IO;
using System.Threading;

namespace CropSim.Core
{
    // JsonTextReader recognizes JSON extensions. This streaming guard admits only JSON
    // lexemes before Newtonsoft performs object/array parsing and value conversion.
    sealed class ResearchJsonText : TextReader
    {
        const int MaximumNumberCharacters = 128;
        const int MaximumStringCharactersOnWire = ResearchJson.MaximumString * 6 + 1;
        enum NumberState { None, Minus, Zero, Integer, Point, Fraction, Exponent, ExponentSign, ExponentDigits }

        readonly TextReader input;
        readonly CancellationToken cancellationToken;
        NumberState number;
        string literal;
        int literalIndex;
        bool inString;
        bool escaped;
        int unicodeDigits;
        int lexemeLength;
        char lastToken;
        long offset;

        internal ResearchJsonText(TextReader input, CancellationToken cancellationToken)
        {
            this.input = input;
            this.cancellationToken = cancellationToken;
        }

        public override int Read(char[] buffer, int index, int count)
        {
            cancellationToken.ThrowIfCancellationRequested();
            int read = input.Read(buffer, index, count);
            for (int i = index; i < index + read; ++i) Scan(buffer[i]);
            if (read == 0 && count != 0) End();
            return read;
        }

        public override int Read()
        {
            cancellationToken.ThrowIfCancellationRequested();
            int value = input.Read();
            if (value < 0) End();
            else Scan((char)value);
            return value;
        }

        void End()
        {
            if (inString || literal != null || !NumberCanEnd()) Invalid();
        }

        void Scan(char ch)
        {
            ++offset;
            if (inString)
            {
                if (++lexemeLength > MaximumStringCharactersOnWire) LexemeLimit("string");
                if (unicodeDigits != 0)
                {
                    if (!Digit(ch) && !(ch >= 'a' && ch <= 'f') && !(ch >= 'A' && ch <= 'F')) Invalid();
                    --unicodeDigits;
                }
                else if (escaped)
                {
                    escaped = false;
                    if (ch == 'u') unicodeDigits = 4;
                    else if ("\"\\/bfnrt".IndexOf(ch) < 0) Invalid();
                }
                else if (ch == '"') inString = false;
                else if (ch == '\\') escaped = true;
                else if (ch < 0x20) Invalid();
                return;
            }

            if (literal != null)
            {
                if (ch != literal[literalIndex++]) Invalid();
                if (literalIndex == literal.Length) literal = null;
                return;
            }

            if (number != NumberState.None)
            {
                if (ContinueNumber(ch))
                {
                    if (++lexemeLength > MaximumNumberCharacters) LexemeLimit("number");
                    return;
                }
                if (!NumberCanEnd() || (!Whitespace(ch) && ",]}".IndexOf(ch) < 0)) Invalid();
                number = NumberState.None;
            }

            if (Whitespace(ch)) return;
            if (ch == '"')
            {
                inString = true;
                lexemeLength = 0;
            }
            else if (ch == '-' || Digit(ch))
            {
                number = ch == '-' ? NumberState.Minus : ch == '0' ? NumberState.Zero : NumberState.Integer;
                lexemeLength = 1;
            }
            else if (ch == 't' || ch == 'f' || ch == 'n')
            {
                literal = ch == 't' ? "true" : ch == 'f' ? "false" : "null";
                literalIndex = 1;
            }
            else if ("{}[],:".IndexOf(ch) < 0 || (lastToken == ',' && (ch == ']' || ch == '}')))
            {
                Invalid();
            }
            lastToken = ch;
        }

        bool ContinueNumber(char ch)
        {
            if (Digit(ch))
            {
                switch (number)
                {
                    case NumberState.Minus: number = ch == '0' ? NumberState.Zero : NumberState.Integer; return true;
                    case NumberState.Zero: return false;
                    case NumberState.Point: number = NumberState.Fraction; return true;
                    case NumberState.Exponent:
                    case NumberState.ExponentSign: number = NumberState.ExponentDigits; return true;
                    default: return true;
                }
            }

            if (ch == '.' && (number == NumberState.Zero || number == NumberState.Integer))
                number = NumberState.Point;
            else if ((ch == 'e' || ch == 'E') &&
                (number == NumberState.Zero || number == NumberState.Integer || number == NumberState.Fraction))
                number = NumberState.Exponent;
            else if ((ch == '-' || ch == '+') && number == NumberState.Exponent)
                number = NumberState.ExponentSign;
            else return false;
            return true;
        }

        bool NumberCanEnd() => number == NumberState.None || number == NumberState.Zero ||
            number == NumberState.Integer || number == NumberState.Fraction || number == NumberState.ExponentDigits;

        static bool Digit(char ch) => ch >= '0' && ch <= '9';
        static bool Whitespace(char ch) => ch == ' ' || ch == '\t' || ch == '\r' || ch == '\n';

        void Invalid() => throw new InvalidDataException($"Invalid research JSON syntax at character {offset}.");
        void LexemeLimit(string kind) => throw new InvalidDataException($"A research JSON {kind} exceeds the import length limit.");
    }
}
