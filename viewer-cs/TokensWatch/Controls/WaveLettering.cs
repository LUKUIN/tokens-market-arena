using System.Globalization;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Animation;

namespace TokensWatch.Controls;

/// <summary>Original market lettering with a system fallback for localized text.</summary>
public sealed class WaveLettering : FrameworkElement
{
    private readonly DrawingGroup _ink = new();

    public WaveLettering()
    {
        Width = 1000;
        Height = 220;
    }

    // Original display lettering for the market warning. Each contour has its own
    // natural width on a 100-unit cap height. Counters use the even-odd fill rule.
    private static Geometry? DisplayLetter(char c)
    {
        string? contour = c switch
        {
            'A' => "M0,99 L12,4 48,0 62,97 40,100 37,78 24,80 22,99 Z M25,60 L35,59 30,23 Z",
            'C' => "M56,38 L33,40 33,21 23,22 24,78 34,77 34,59 57,56 56,88 47,98 11,100 2,89 0,13 12,2 45,0 55,9 Z",
            'E' => "M0,3 L51,0 49,22 24,23 24,40 44,38 44,58 24,59 25,77 51,75 50,98 2,100 Z",
            'F' => "M0,3 L54,0 52,23 25,23 26,42 46,40 45,61 26,62 27,98 2,100 Z",
            'G' => "M57,31 L34,33 33,21 23,21 23,79 35,78 35,59 29,59 29,43 58,41 57,89 48,98 10,100 1,89 0,12 11,2 46,0 56,10 Z",
            'H' => "M0,2 L23,0 24,38 35,37 34,3 58,1 59,97 36,100 35,59 23,61 24,98 1,99 Z",
            'I' => "M0,2 L25,0 24,97 1,100 Z",
            'L' => "M0,3 L25,0 24,76 50,74 49,98 2,100 Z",
            'N' => "M0,2 L21,1 40,53 37,2 59,0 60,98 40,100 20,50 23,98 1,99 Z",
            'O' => "M0,13 L11,2 47,0 58,11 60,86 49,98 12,100 2,90 Z M24,22 L25,79 36,78 35,21 Z",
            'P' => "M0,2 L46,0 56,10 56,53 46,64 25,66 26,99 2,100 Z M24,21 L25,46 34,45 34,20 Z",
            'R' => "M0,2 L47,0 56,9 55,48 47,56 60,96 36,100 26,63 23,63 24,98 1,99 Z M23,20 L24,44 34,43 34,19 Z",
            'S' => "M53,30 L32,32 32,20 22,21 22,34 52,53 55,60 54,89 44,98 10,100 1,90 0,67 22,66 23,80 33,79 32,65 3,45 0,38 1,12 10,2 44,0 54,10 Z",
            'T' => "M0,2 L59,0 57,23 40,23 42,98 17,100 16,24 1,25 Z",
            'U' => "M0,3 L23,0 24,78 35,77 35,3 58,1 58,87 47,98 13,100 2,90 Z",
            'V' => "M0,3 L25,0 31,67 38,2 61,0 46,98 15,100 Z",
            'W' => "M0,3 L23,0 28,60 37,9 53,8 62,60 67,1 89,3 76,98 52,100 45,55 37,97 13,99 Z",
            'Y' => "M0,2 L25,0 33,37 41,1 64,3 44,62 45,97 21,100 20,61 Z",
            '!' => "M0,3 L28,0 23,69 4,70 Z M3,78 L25,76 25,98 4,100 Z",
            _ => null
        };
        return contour == null ? null : Geometry.Parse(contour).Clone();
    }
    public void SetText(string text, bool animate)
    {
        bool chinese = text.Any(c => c >= 0x4e00);
        var face = new Typeface(new FontFamily(chinese ? "Microsoft YaHei UI" : "Arial Black"),
                                FontStyles.Normal, FontWeights.Black, FontStretches.Normal);
        using (var dc = _ink.Open())
        {
            var line = text;
            var glyphs = new GeometryGroup();
            double x = 0;
            for (int i = 0; i < line.Length; i++)
            {
                var letter = new FormattedText(line[i].ToString(), CultureInfo.InvariantCulture,
                    FlowDirection.LeftToRight, face, 100, Brushes.Black, 1);
                if (line[i] == ' ') { x += 35; continue; }
                var path = DisplayLetter(line[i]) ?? letter.BuildGeometry(new Point());
                var box = path.Bounds;
                if (box.IsEmpty) continue;
                double u = 2.0*i/Math.Max(1,line.Length-1)-1;
                var matrix = Matrix.Identity;
                matrix.Translate(-box.Left, chinese ? -letter.Baseline + 84 : -box.Top);
                matrix.Scale(1, chinese ? 1 : 1 + .043*Math.Cos(i*2.5));
                matrix.RotateAt(chinese ? 0 : 2.8*Math.Sin(i*2.2)-u*1.3, box.Width/2, box.Height/2);
                matrix.Translate(x, chinese ? 0 : u*u*4 + Math.Sin(i*3.9)*1.7);
                var placement = new TransformGroup();
                placement.Children.Add(new MatrixTransform(matrix));
                if (animate)
                {
                    var nudge = new TranslateTransform();
                    var settle = new DoubleAnimationUsingKeyFrames { FillBehavior = FillBehavior.Stop };
                    double phase = 175.0*i/Math.Max(1,line.Length-1);
                    double lift = chinese ? 6 : 11;
                    settle.KeyFrames.Add(new LinearDoubleKeyFrame(0, TimeSpan.FromMilliseconds(phase)));
                    settle.KeyFrames.Add(new LinearDoubleKeyFrame(-lift, TimeSpan.FromMilliseconds(phase+90)));
                    settle.KeyFrames.Add(new LinearDoubleKeyFrame(0, TimeSpan.FromMilliseconds(phase+240)));
                    nudge.BeginAnimation(TranslateTransform.YProperty, settle);
                    placement.Children.Add(nudge);
                }
                path.Transform = placement;
                glyphs.Children.Add(path);
                x += box.Width + (chinese ? 7 : 11);
            }
            if (glyphs.Bounds.IsEmpty) return;
            var b = glyphs.Bounds;
            double w = 960;
            double h = chinese ? 75 : 41;
            double y = (Height - h)/2 - 4;
            glyphs.Transform = new MatrixTransform(w/b.Width, 0, 0, h/b.Height,
                (Width-w)/2-b.Left*w/b.Width, y-b.Top*h/b.Height);
            var dark = new SolidColorBrush(Color.FromRgb(9, 4, 5));
            var outline = new Pen(dark, chinese ? 9 : 6.5) { LineJoin=PenLineJoin.Round };
            dc.PushTransform(new TranslateTransform(2, chinese ? 6 : 4));
            dc.DrawGeometry(dark, outline, glyphs);
            dc.Pop();
            dc.DrawGeometry(dark, outline, glyphs);
            var fill = new LinearGradientBrush(Color.FromRgb(255,64,55), Color.FromRgb(183,5,5), 90);
            fill.GradientStops.Add(new GradientStop(Color.FromRgb(244,25,22), .52));
            dc.DrawGeometry(fill, new Pen(fill, chinese ? 2 : .35) { LineJoin = PenLineJoin.Round }, glyphs);
        }
        InvalidateVisual();
    }

    protected override void OnRender(DrawingContext dc) => dc.DrawDrawing(_ink);
}
