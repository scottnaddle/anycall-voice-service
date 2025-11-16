package com.anycall.ui.navigation

import androidx.compose.runtime.Composable
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.anycall.ui.conversation.ConversationScreen
import com.anycall.ui.emergency.EmergencyContactScreen
import com.anycall.ui.settings.SettingsScreen
import com.anycall.ui.main.MainScreen

/**
 * Navigation setup for Anycall Voice Service
 * Simple, clear navigation designed for senior users
 */
@Composable
fun AnycallNavigation() {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = "main"
    ) {
        composable("main") {
            MainScreen(navController = navController)
        }
        composable("conversation") {
            ConversationScreen(navController = navController)
        }
        composable("settings") {
            SettingsScreen(navController = navController)
        }
        composable("emergency") {
            EmergencyContactScreen(navController = navController)
        }
    }
}