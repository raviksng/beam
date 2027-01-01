package local.beam.tv;
import android.app.*;
import android.os.*;
import android.content.*;
import android.graphics.*;
import android.graphics.drawable.*;
import android.net.Uri;
import android.speech.RecognizerIntent;
import android.view.*;
import android.widget.*;
import java.util.*;

public class Main extends Activity {
 final String[][] services={{"YouTube","com.google.android.youtube.tv"},{"Netflix","com.netflix.ninja"},{"Disney+","com.disney.disneyplus"},{"Prime Video","com.amazon.amazonvideo.livingroom"},{"Hulu","com.hulu.livingroomplus"},{"Max","com.wbd.stream"},{"Peacock","com.peacocktv.peacockandroid"},{"Apple TV","com.apple.atve.androidtv.appletv"},{"Spotify","com.spotify.tv.android"}};
 LinearLayout body; TextView status; EditText field; SharedPreferences prefs;
 int dp(int x){return Math.round(x*getResources().getDisplayMetrics().density);}
 GradientDrawable bg(int c){GradientDrawable d=new GradientDrawable();d.setColor(c);d.setCornerRadius(dp(13));return d;}
 LinearLayout row(){
  LinearLayout r=new LinearLayout(this);r.setGravity(Gravity.CENTER_VERTICAL);
  body.addView(r,-1,dp(62));return r;
 }
 TextView label(String s,int size,int color){
  TextView v=new TextView(this);v.setText(s);v.setTextSize(size);v.setTextColor(color);v.setPadding(dp(5),dp(4),0,dp(4));body.addView(v);return v;
 }
 Button action(LinearLayout r,String title,Runnable f){
  Button b=new Button(this);b.setAllCaps(false);b.setText(title);b.setTextSize(16);b.setSingleLine(true);
  b.setBackground(bg(0xff29283f));b.setTextColor(Color.WHITE);
  b.setOnFocusChangeListener((v,on)->{
   b.setBackground(bg(on?0xffd9caff:0xff29283f));b.setTextColor(on?0xff151028:Color.WHITE);
   b.animate().scaleX(on?1.035f:1).scaleY(on?1.06f:1).setDuration(100).start();
  });
  b.setOnClickListener(v->f.run());
  LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,dp(48),1);lp.setMargins(dp(5),0,dp(5),0);r.addView(b,lp);return b;
 }
 public void onCreate(Bundle saved){
  super.onCreate(saved);
  prefs=getSharedPreferences("beam",MODE_PRIVATE);
  ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);
  scroll.setBackground(new GradientDrawable(GradientDrawable.Orientation.TR_BL,new int[]{0xff49316e,0xff17162b,0xff0d0e19}));
  body=new LinearLayout(this);body.setOrientation(LinearLayout.VERTICAL);body.setPadding(dp(44),dp(26),dp(44),dp(28));
  scroll.addView(body);setContentView(scroll);
  label("▶   B E A M",15,0xffcbbaff).setTypeface(Typeface.DEFAULT_BOLD);
  label("What do you want to watch?",33,Color.WHITE).setTypeface(Typeface.DEFAULT_BOLD);
  status=label("Try “Open Netflix” or “Nature documentaries on YouTube”",16,0xffd5cfe7);
  LinearLayout input=row();Button speak=action(input,"Speak",this::listen);
  field=new EditText(this);field.setHint("Title or app");field.setTextSize(18);field.setSingleLine(true);
  field.setImeOptions(android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH);
  field.setOnEditorActionListener((v,id,e)->{route(field.getText().toString());return true;});
  input.addView(field,new LinearLayout.LayoutParams(0,dp(50),2.5f));
  action(input,"Search",()->route(field.getText().toString()));
  label("STREAMING",13,0xffb4abc8);
  LinearLayout line=null;int index=0;
  for(String[] a:services){
   if(index++%5==0)line=row();
   action(line,a[0],()->launch(a));
  }
  action(line,"Local video",this::local);
  LinearLayout options=row();
  Button auto=action(options,"",()->{});
  auto.setText(autoText());
  auto.setOnClickListener(v->{prefs.edit().putBoolean("auto",!prefs.getBoolean("auto",false)).apply();auto.setText(autoText());});
  action(options,"TV search",()->search(field.getText().toString(),null));
  action(options,"App settings",()->{if(!go(new Intent("android.settings.APPLICATION_SETTINGS")))status.setText("Use Home to see all apps.");});
  label("Voice uses your TV’s speech service. Streaming apps handle sign-in and playback.",13,0xffb4abc8);
  speak.requestFocus();
  String q=getIntent().getStringExtra(SearchManager.QUERY);
  if(saved==null && q!=null)route(q);
  else if(saved==null && prefs.getBoolean("auto",false))speak.postDelayed(this::listen,400);
 }
 String autoText(){return "Voice on launch   "+(prefs.getBoolean("auto",false)?"On":"Off");}
 boolean go(Intent i){
  try{startActivity(i);return true;}catch(ActivityNotFoundException|SecurityException e){return false;}
 }
 void listen(){
  Intent i=new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
  i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
  i.putExtra(RecognizerIntent.EXTRA_PROMPT,"What do you want to watch?");
  try{startActivityForResult(i,1);}catch(RuntimeException e){status.setText("Voice input unavailable. Use the keyboard mic or type a title.");field.requestFocus();}
 }
 void local(){
  Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("video/*");
  try{startActivityForResult(i,2);}catch(RuntimeException e){status.setText("No file picker here. Open a video from a TV file manager.");}
 }
 protected void onActivityResult(int id,int result,Intent data){
  super.onActivityResult(id,result,data);
  if(result!=RESULT_OK||data==null)return;
  if(id==1){
   ArrayList<String> words=data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
   if(words!=null&&!words.isEmpty())route(words.get(0));
  }else if(id==2&&data.getData()!=null){
   Uri uri=data.getData();
   Dialog player=new Dialog(this,android.R.style.Theme_Material_NoActionBar_Fullscreen);
   VideoView video=new VideoView(this);player.setContentView(video);
   MediaController controls=new MediaController(this);controls.setAnchorView(video);video.setMediaController(controls);
   player.setOnDismissListener(d->video.stopPlayback());video.setOnCompletionListener(v->player.dismiss());
   video.setOnErrorListener((v,w,e)->{player.dismiss();status.setText("This video format could not be played.");return true;});
   player.show();video.setVideoURI(uri);video.requestFocus();video.start();
  }
 }
 void launch(String[] app){
  Intent i=getPackageManager().getLeanbackLaunchIntentForPackage(app[1]);
  if(i==null)i=getPackageManager().getLaunchIntentForPackage(app[1]);
  if(i!=null&&go(i))return;
  status.setText(app[0]+" unavailable. Check the TV app store.");
  go(new Intent(Intent.ACTION_VIEW,Uri.parse("market://details?id="+app[1])).setPackage("com.android.vending"));
 }
 void route(String raw){
  String q=raw.trim().toLowerCase(Locale.ROOT).replaceAll("[.!?]+$","").replaceAll("^(please )?(play|watch|show me|open|launch|search for|i want to watch) +","");
  q=q.replace("disney plus","disney+").replace("amazon prime video","prime video").replace("hbo max","max").replace("you tube","youtube");
  if(q.equals("local video")||q.equals("my videos")){local();return;}
  for(String[] a:services){
   String n=a[0].toLowerCase(Locale.ROOT);
   if(q.equals(n)){launch(a);return;}
   if(q.endsWith(" on "+n)){search(q.substring(0,q.length()-4-n.length()),a);return;}
   if(q.startsWith(n+" ")){search(q.substring(n.length()+1),a);return;}
  }
  search(q,null);
 }
 void search(String q,String[] app){
  field.setText(q);
  if(q.trim().isEmpty()){field.requestFocus();status.setText("Enter a title first.");return;}
  status.setText("Searching for “"+q+"”");
  if(app!=null){
   if(go(new Intent(Intent.ACTION_SEARCH).setPackage(app[1]).putExtra(SearchManager.QUERY,q)))return;
   if(app==services[0]&&go(new Intent(Intent.ACTION_VIEW,Uri.parse("https://www.youtube.com/results?search_query="+Uri.encode(q))).setPackage(app[1])))return;
  }
  if(go(new Intent("android.search.action.GLOBAL_SEARCH").putExtra(SearchManager.QUERY,q)))return;
  if(go(new Intent(Intent.ACTION_SEARCH).setPackage("com.google.android.katniss").putExtra(SearchManager.QUERY,q)))return;
  if(app!=null){status.setText("Search inside "+app[0]+" for “"+q+"”.");launch(app);}
  else status.setText("TV search unavailable. Say a title followed by “on YouTube” or open an app.");
 }
}
