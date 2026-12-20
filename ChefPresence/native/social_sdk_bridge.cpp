#define DISCORDPP_IMPLEMENTATION
#include "discordpp.h"
#include <atomic>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <memory>
#include <mutex>
#include <queue>
#include <sstream>
#include <string>
#include <thread>
#include <vector>
namespace{std::atomic<bool>running{true};std::mutex qm,om;std::queue<std::string>q;
void say(const std::string&s){std::lock_guard<std::mutex>l(om);std::cout<<s<<std::endl;}
std::string dec(const std::string&s){const std::string a="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";std::string o;int v=0,b=-8;for(unsigned char c:s){if(c=='=')break;auto p=a.find(c);if(p==std::string::npos)continue;v=(v<<6)+static_cast<int>(p);b+=6;if(b>=0){o.push_back(static_cast<char>((v>>b)&255));b-=8;}}return o;}
std::vector<std::string>split(const std::string&s){std::vector<std::string>v;std::stringstream ss(s);std::string x;while(std::getline(ss,x,'\t'))v.push_back(x);return v;}}
int main(int argc,char**argv){if(argc!=2)return 2;uint64_t id=0;try{id=std::stoull(argv[1]);}catch(...){return 2;}auto client=std::make_shared<discordpp::Client>();client->SetApplicationId(id);
std::thread reader([]{std::string s;while(running&&std::getline(std::cin,s)){std::lock_guard<std::mutex>l(qm);q.push(s);if(s=="QUIT")break;}running=false;});say("READY");
while(running){std::queue<std::string>w;{std::lock_guard<std::mutex>l(qm);std::swap(w,q);}while(!w.empty()){auto s=w.front();w.pop();if(s=="QUIT"){running=false;break;}if(s=="CLEAR"){client->ClearRichPresence();say("OK:CLEARED");continue;}auto f=split(s);if(f.size()!=4||f[0]!="SET"){say("ERROR:BAD_COMMAND");continue;}discordpp::Activity a;a.SetType(discordpp::ActivityTypes::Playing);auto n=dec(f[1]),d=dec(f[2]),st=dec(f[3]);if(!n.empty())a.SetName(n);if(!d.empty())a.SetDetails(d);if(!st.empty())a.SetState(st);client->UpdateRichPresence(std::move(a),[](discordpp::ClientResult r){say(r.Successful()?"OK:UPDATED":"ERROR:UPDATE_FAILED");});}discordpp::RunCallbacks();std::this_thread::sleep_for(std::chrono::milliseconds(10));}
client->ClearRichPresence();if(reader.joinable())reader.join();return 0;}
