using System;
using System.IO;
using System.Drawing;
using System.Drawing.Text;
// Compile the Chinese guard label into BC3 glyph blocks, bottom row first.
class GuardFont {
 static void Main(){
  using(var canvas=new Bitmap(152,44))
  using(var g=Graphics.FromImage(canvas))
  using(var font=new Font("Microsoft YaHei",38,FontStyle.Bold,GraphicsUnit.Pixel))
  using(var format=new StringFormat())
  using(var output=new BinaryWriter(File.Create("guard.bc3"))){
   g.Clear(Color.FromArgb(33,33,33));
   format.Alignment=format.LineAlignment=StringAlignment.Center;
   g.TextRenderingHint=TextRenderingHint.AntiAliasGridFit;
   g.DrawString("守 卫",font,Brushes.White,new RectangleF(0,-2,152,48),format);
   int[] codes={1,3,2,0};
   for(int y=43;y>0;y-=4)for(int x=0;x<152;x+=4){
    output.Write((ulong)255);
    output.Write((ushort)65535);
    output.Write((ushort)0x2104);
    uint bits=0;
    for(int i=0;i<16;i++){
     int k=(canvas.GetPixel(x+i%4,y-i/4).R-33+37)/74;
     bits|=(uint)codes[k]<<(i*2);
    }
    output.Write(bits);
   }
  }
 }
}
